import logging
import math
import re
import threading
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

_MODEL_NAME = "distilgpt2"
_MAX_CONTEXT_TOKENS = 1024
_STRIDE_TOKENS = 512
_COLD_START_SKIP_TOKENS = 8
_MIN_TOKENS_FOR_SKIP = 20

_model_lock = threading.Lock()
_tokenizer: Any = None
_model: Any = None
_torch_module: Any = None
_load_attempted = False


def _load_distilgpt2() -> Tuple[Any, Any, Any]:
    """Lazily load and cache the local distilgpt2 tokenizer and causal LM."""
    global _tokenizer, _model, _torch_module, _load_attempted
    if _model is not None and _tokenizer is not None and _torch_module is not None:
        return _tokenizer, _model, _torch_module

    with _model_lock:
        if _model is not None and _tokenizer is not None and _torch_module is not None:
            return _tokenizer, _model, _torch_module
        if _load_attempted:
            return None, None, None

        _load_attempted = True
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            tokenizer = AutoTokenizer.from_pretrained(_MODEL_NAME)
            if tokenizer.pad_token is None:
                tokenizer.pad_token = tokenizer.eos_token
            model = AutoModelForCausalLM.from_pretrained(_MODEL_NAME)
            model.eval()

            _torch_module = torch
            _tokenizer = tokenizer
            _model = model
        except Exception as exc:
            logger.warning("Failed to load local %s model: %s", _MODEL_NAME, exc)
            return None, None, None

    return _tokenizer, _model, _torch_module


def _extract_token_nll_and_ranks(
    text: str, tokenizer: Any, model: Any, torch: Any
) -> Tuple[List[float], List[int], List[Tuple[int, int]]]:
    """Run a single strided pass over distilgpt2 to collect per-token NLL, top-k ranks, and char offsets."""
    enc = tokenizer(text, return_tensors="pt", return_offsets_mapping=True, truncation=False)
    input_ids = enc["input_ids"]
    offsets = enc["offset_mapping"][0].tolist()
    seq_len = int(input_ids.size(1))
    if seq_len < 2:
        return [], [], []

    device = next(model.parameters()).device
    token_nlls: List[float] = []
    token_ranks: List[int] = []
    token_offsets: List[Tuple[int, int]] = []
    prev_end_loc = 0

    with torch.no_grad():
        for begin_loc in range(0, seq_len, _STRIDE_TOKENS):
            end_loc = min(begin_loc + _MAX_CONTEXT_TOKENS, seq_len)
            trg_len = end_loc - prev_end_loc
            chunk_ids = input_ids[:, begin_loc:end_loc].to(device)
            logits = model(chunk_ids).logits[0, :-1]  # predicts chunk_ids[:, 1:]
            targets = chunk_ids[0, 1:]
            log_probs = torch.log_softmax(logits, dim=-1)
            nlls = -log_probs.gather(1, targets.unsqueeze(1)).squeeze(1)

            target_logits = logits.gather(1, targets.unsqueeze(1))
            ranks = (logits > target_logits).sum(dim=-1)

            # Determine which target positions in this chunk are newly scored (not covered by previous window)
            chunk_len = int(chunk_ids.size(1))
            start_target_idx = 0 if begin_loc == 0 else max(0, chunk_len - 1 - trg_len)

            for idx in range(start_target_idx, chunk_len - 1):
                global_token_idx = begin_loc + idx + 1
                nll_val = float(nlls[idx].item())
                if math.isfinite(nll_val):
                    token_nlls.append(nll_val)
                    token_ranks.append(int(ranks[idx].item()))
                    ts, te = offsets[global_token_idx]
                    token_offsets.append((int(ts), int(te)))

            prev_end_loc = end_loc
            if end_loc == seq_len:
                break

    return token_nlls, token_ranks, token_offsets


def _split_sentences(text: str) -> List[str]:
    """Split text into non-empty sentences."""
    raw = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [s.strip() for s in raw if s.strip()]


def _perplexity_to_ai_score(perplexity: Optional[float]) -> Optional[float]:
    """Map in-context distilgpt2 token perplexity smoothly into [0, 1] AI likelihood."""
    if perplexity is None or not math.isfinite(perplexity):
        return None
    # In-context distilgpt2 perplexity: modern LLMs typically score ~12-40; human prose scores ~55-150+.
    exponent = max(-20.0, min(20.0, (perplexity - 46.0) / 11.0))
    return 1.0 / (1.0 + math.exp(exponent))


def compute_distilgpt2_metrics(text: str) -> Dict[str, Any]:
    """Compute document/in-context token perplexity, top-10 concentration, and sentence burstiness via distilgpt2."""
    tokenizer, model, torch = _load_distilgpt2()
    if tokenizer is None or model is None or torch is None:
        return {
            "available": False,
            "model": _MODEL_NAME,
            "perplexity": None,
            "inContextPerplexity": None,
            "top10Fraction": None,
            "perplexityAiScore": None,
            "sentencePerplexities": [],
            "sentencePerplexityStd": None,
            "sentencePerplexityCv": None,
        }

    token_nlls, token_ranks, token_offsets = _extract_token_nll_and_ranks(
        text, tokenizer, model, torch
    )
    if not token_nlls:
        return {
            "available": False,
            "model": _MODEL_NAME,
            "perplexity": None,
            "inContextPerplexity": None,
            "top10Fraction": None,
            "perplexityAiScore": None,
            "sentencePerplexities": [],
            "sentencePerplexityStd": None,
            "sentencePerplexityCv": None,
        }

    doc_ppl = round(math.exp(min(sum(token_nlls) / len(token_nlls), 20.0)), 3)

    # Skip the initial cold-start tokens so short 40-60 word passages aren't penalized for zero prior context.
    skip = _COLD_START_SKIP_TOKENS if len(token_nlls) > _MIN_TOKENS_FOR_SKIP else 0
    ctx_nlls = token_nlls[skip:]
    ctx_ranks = token_ranks[skip:]
    in_ctx_ppl = round(math.exp(min(sum(ctx_nlls) / len(ctx_nlls), 20.0)), 3)
    top10_frac = round(sum(1 for r in ctx_ranks if r < 10) / len(ctx_ranks), 3)

    # Compute contextual sentence-level perplexities using character spans (skipping cold-start tokens)
    sent_ppls: List[float] = []
    for match in re.finditer(r"[^.!?\n]+[.!?]?", text):
        sentence = match.group().strip()
        if len(sentence.split()) < 4:
            continue
        start, end = match.span()
        sent_nlls = [
            token_nlls[idx]
            for idx in range(skip, len(token_nlls))
            if token_offsets[idx][1] > start and token_offsets[idx][0] < end
        ]
        if len(sent_nlls) >= 3:
            sent_ppls.append(round(math.exp(min(sum(sent_nlls) / len(sent_nlls), 20.0)), 3))

    # Fallback for short texts where skipping cold-start leaves < 2 sentences: measure sliding 10-token chunk variance.
    burst_series = sent_ppls
    if len(burst_series) < 2 and len(ctx_nlls) >= 16:
        step = max(6, len(ctx_nlls) // 4)
        burst_series = [
            round(math.exp(min(sum(ctx_nlls[i : i + step]) / len(ctx_nlls[i : i + step]), 20.0)), 3)
            for i in range(0, len(ctx_nlls) - step + 1, step)
        ]

    sent_std: Optional[float] = None
    sent_cv: Optional[float] = None
    if len(burst_series) >= 2:
        mean_ppl = sum(burst_series) / len(burst_series)
        variance = sum((p - mean_ppl) ** 2 for p in burst_series) / len(burst_series)
        sent_std = round(math.sqrt(variance), 3)
        sent_cv = round(sent_std / mean_ppl, 3) if mean_ppl > 0 else 0.0

    return {
        "available": True,
        "model": _MODEL_NAME,
        "perplexity": in_ctx_ppl,
        "documentPerplexity": doc_ppl,
        "inContextPerplexity": in_ctx_ppl,
        "top10Fraction": top10_frac,
        "perplexityAiScore": _perplexity_to_ai_score(in_ctx_ppl),
        "sentencePerplexities": sent_ppls,
        "sentencePerplexityStd": sent_std,
        "sentencePerplexityCv": sent_cv,
    }


def get_text_stats(text: str) -> Dict[str, Any]:
    sentences = _split_sentences(text)
    words = [w for w in re.split(r"\s+", text) if w.strip()]
    unique_words = {re.sub(r"[^a-z]", "", w.lower()) for w in words}

    return {
        "charCount": len(text),
        "wordCount": len(words),
        "sentenceCount": len(sentences),
        "avgWordsPerSentence": len(words) / len(sentences) if sentences else 0,
        "uniqueWordRatio": len(unique_words) / len(words) if words else 0,
        "avgWordLength": sum(len(w) for w in words) / len(words) if words else 0,
    }


def calculate_burstiness(text: str, ppl_cv: Optional[float] = None) -> Dict[str, Any]:
    sentences = _split_sentences(text)
    if len(sentences) < 2 and ppl_cv is None:
        return {"score": 0.5, "variance": "0.00", "meaning": "insufficient_data"}

    len_cv = 0.0
    variance = 0.0
    std_dev = 0.0
    if len(sentences) >= 2:
        lengths = [len(re.split(r"\s+", s)) for s in sentences]
        mean = sum(lengths) / len(lengths)
        variance = sum((length - mean) ** 2 for length in lengths) / len(lengths)
        std_dev = math.sqrt(variance)
        len_cv = std_dev / mean if mean > 0 else 0.0

    len_score = min(1.0, len_cv / 0.5) if len(sentences) >= 2 else 0.5
    if ppl_cv is not None:
        ppl_burst_score = min(1.0, ppl_cv / 0.7)
        score = 0.7 * ppl_burst_score + 0.3 * len_score
    else:
        score = len_score

    meaning = "mixed"
    if score < 0.35:
        meaning = "uniform_ai_pattern"
    elif score > 0.65:
        meaning = "varied_human_pattern"

    return {
        "score": round(score, 3),
        "variance": f"{variance:.2f}",
        "stdDev": f"{std_dev:.2f}",
        "coefficientOfVariation": f"{len_cv:.3f}",
        "perplexityCv": f"{ppl_cv:.3f}" if ppl_cv is not None else None,
        "meaning": meaning,
    }


def calculate_vocabulary_diversity(text: str) -> Dict[str, Any]:
    words = [w for w in re.split(r"\s+", text.lower()) if len(w) > 2]
    unique_words = {re.sub(r"[^a-z]", "", w) for w in words}

    if len(words) < 10:
        return {"score": 0.5, "ratio": 0, "meaning": "insufficient_data"}

    window_size = min(100, len(words))
    total_ttr = 0.0
    windows = 0

    for i in range(0, len(words) - window_size + 1, 50):
        window = words[i : i + window_size]
        unique_in_window = {re.sub(r"[^a-z]", "", w) for w in window}
        total_ttr += len(unique_in_window) / len(window)
        windows += 1

    avg_ttr = total_ttr / windows if windows > 0 else len(unique_words) / len(words)

    if avg_ttr > 0.7:
        score = 0.3
    elif avg_ttr > 0.5:
        score = 0.5
    else:
        score = 0.7

    meaning = "normal"
    if avg_ttr > 0.65:
        meaning = "high_diversity_ai_pattern"
    elif avg_ttr < 0.4:
        meaning = "low_diversity"

    return {
        "score": score,
        "ratio": f"{avg_ttr:.3f}",
        "uniqueWords": len(unique_words),
        "totalWords": len(words),
        "meaning": meaning,
    }


def detect_ai_patterns(text: str) -> Dict[str, Any]:
    patterns = [
        {"regex": r"\b(In conclusion|To summarize|In summary|Overall)\b", "name": "summary_phrases", "weight": 0.6},
        {"regex": r"\b(It's important to note|It is worth noting|Notably)\b", "name": "hedging_phrases", "weight": 0.7},
        {"regex": r"\b(Furthermore|Moreover|Additionally|In addition)\b", "name": "transition_words", "weight": 0.4},
        {"regex": r"\b(delve|tapestry|multifaceted|paradigm|synergy|leverage)\b", "name": "ai_favorite_words", "weight": 0.8},
        {"regex": r"\b(As an AI|I cannot|I don't have personal)\b", "name": "ai_self_reference", "weight": 1.0},
        {"regex": r"\b(the (landscape|realm|world) of)\b", "name": "ai_metaphors", "weight": 0.7},
        {"regex": r"\b(plays a (crucial|vital|pivotal|key) role)\b", "name": "ai_cliches", "weight": 0.6},
        {"regex": r"\b(It's essential to|It is essential to|It's crucial to)\b", "name": "prescriptive_phrases", "weight": 0.5},
    ]

    found = []
    total_weight = 0.0

    for p in patterns:
        matches = re.findall(p["regex"], text, re.IGNORECASE)
        if matches:
            matches_str = [m[0] if isinstance(m, tuple) else m for m in matches]
            found.append({
                "pattern": p["name"],
                "count": len(matches),
                "examples": matches_str[:3],
                "weight": p["weight"],
            })
            total_weight += p["weight"] * min(len(matches), 3)

    score = min(1.0, total_weight / 5.0)
    meaning = "few_ai_patterns"
    if score > 0.6:
        meaning = "strong_ai_patterns"
    elif score > 0.3:
        meaning = "some_ai_patterns"

    return {
        "score": score,
        "patternsFound": len(found),
        "patterns": found,
        "meaning": meaning,
    }


def analyze_sentence_starters(text: str) -> Dict[str, Any]:
    sentences = [s for s in re.split(r"[.!?]+", text) if len(s.strip()) > 5]
    if len(sentences) < 5:
        return {"score": 0.5, "meaning": "insufficient_data"}

    starters = []
    for s in sentences:
        words = re.split(r"\s+", s.strip())
        starters.append(" ".join(words[:2]).lower())

    unique_starters = set(starters)
    variety = len(unique_starters) / len(starters)

    score = min(1.0, variety * 1.5)
    meaning = "repetitive_starts" if variety < 0.5 else "varied_starts"

    return {
        "score": score,
        "variety": f"{variety:.3f}",
        "uniqueStarters": len(unique_starters),
        "totalSentences": len(sentences),
        "meaning": meaning,
    }


def analyze_text(text: str) -> Dict[str, Any]:
    """Run local statistical analysis combining distilgpt2 perplexity/burstiness and lexical heuristics."""
    stats = get_text_stats(text)
    lm_metrics = compute_distilgpt2_metrics(text)
    burstiness = calculate_burstiness(text, ppl_cv=lm_metrics["sentencePerplexityCv"])
    vocabulary = calculate_vocabulary_diversity(text)
    patterns = detect_ai_patterns(text)
    starters = analyze_sentence_starters(text)

    ppl_ai_prob = lm_metrics.get("perplexityAiScore")
    top10_frac = lm_metrics.get("top10Fraction")
    if ppl_ai_prob is not None:
        # Top-10 token concentration: AI prose typically puts >= 57% of in-context tokens in GPT-2's top 10.
        top10_ai_prob = max(0.0, min(1.0, ((top10_frac or 0.55) - 0.45) / 0.25))
        # Lexical AI clichés act as an additive signal when present rather than penalizing short clean AI prose.
        pattern_boost = min(0.15, patterns["score"] * 0.20)
        ai_prob = (
            ppl_ai_prob * 0.60
            + (1.0 - burstiness["score"]) * 0.20
            + top10_ai_prob * 0.12
            + (1.0 - (vocabulary["score"] * 0.5 + starters["score"] * 0.5)) * 0.08
            + pattern_boost
        )
    else:
        human_prob = (
            burstiness["score"] * 0.25
            + vocabulary["score"] * 0.15
            + (1.0 - patterns["score"]) * 0.35
            + starters["score"] * 0.25
        )
        ai_prob = 1.0 - human_prob

    ai_prob = max(0.0, min(1.0, ai_prob))
    ai_score_int = round(ai_prob * 100)
    human_score_int = 100 - ai_score_int

    return {
        "stats": stats,
        "metrics": {
            "perplexity": {
                "value": lm_metrics["perplexity"],
                "documentPerplexity": lm_metrics.get("documentPerplexity"),
                "top10Fraction": top10_frac,
                "sentenceStd": lm_metrics["sentencePerplexityStd"],
                "sentenceCv": lm_metrics["sentencePerplexityCv"],
                "model": lm_metrics["model"],
                "available": lm_metrics["available"],
            },
            "burstiness": burstiness,
            "vocabulary": vocabulary,
            "patterns": patterns,
            "starters": starters,
        },
        "scores": {
            "aiScore": ai_score_int,
            "humanScore": human_score_int,
            "confidence": round(abs(ai_prob - 0.5) * 200),
        },
    }
