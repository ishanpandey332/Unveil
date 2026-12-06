import asyncio
import json
import logging
from typing import Any, Dict, Optional, Sequence, Tuple

from groq import AsyncGroq

from app.config.settings import settings
from app.utils.parse_ai import parse_ai_response
from app.utils.text_analysis import analyze_text

logger = logging.getLogger(__name__)

GROQ_TEXT_MODELS: Tuple[str, ...] = (
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
)

TEXT_DETECTION_RESPONSE_FORMAT: Dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "text_detection_analysis",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "llmAiScore": {"type": "number"},
                "reason": {"type": "string"},
                "highlights": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "phrase": {"type": "string"},
                            "reason": {"type": "string"},
                            "severity": {
                                "type": "string",
                                "enum": ["high", "medium", "low"],
                            },
                        },
                        "required": ["phrase", "reason", "severity"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["llmAiScore", "reason", "highlights"],
            "additionalProperties": False,
        },
    },
}

FAKENEWS_RESPONSE_FORMAT: Dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "fakenews_analysis",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "groundedVerdict": {
                    "type": "string",
                    "enum": ["supported", "refuted", "unverifiable"],
                },
                "verdict": {
                    "type": "string",
                    "enum": ["true", "false", "misleading", "unverified"],
                },
                "credibilityScore": {"type": "number"},
                "reason": {"type": "string"},
                "sources": {"type": "array", "items": {"type": "string"}},
                "flags": {"type": "array", "items": {"type": "string"}},
            },
            "required": [
                "groundedVerdict",
                "verdict",
                "credibilityScore",
                "reason",
                "sources",
                "flags",
            ],
            "additionalProperties": False,
        },
    },
}

_groq_client: Optional[AsyncGroq] = None


def get_groq_client() -> Optional[AsyncGroq]:
    """Return a shared AsyncGroq client when GROQ_API_KEY is configured."""
    global _groq_client
    if not settings.groq_api_key:
        return None
    if _groq_client is None:
        _groq_client = AsyncGroq(api_key=settings.groq_api_key)
    return _groq_client


def _parse_structured_json(raw_content: Optional[str]) -> Optional[Dict[str, Any]]:
    if not raw_content:
        return None
    try:
        parsed = json.loads(raw_content)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    fallback = parse_ai_response(raw_content)
    return fallback if isinstance(fallback, dict) else None


async def call_groq_with_fallback(
    messages: Sequence[Dict[str, Any]],
    response_format: Dict[str, Any],
    models: Sequence[str] = GROQ_TEXT_MODELS,
    temperature: float = 0.1,
    max_completion_tokens: int = 2048,
    timeout: float = 25.0,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Call Groq chat completions with strict JSON schema and ordered model fallback."""
    client = get_groq_client()
    if client is None:
        return None, None

    for model_name in models:
        try:
            completion = await client.chat.completions.create(
                model=model_name,
                messages=list(messages),
                response_format=response_format,
                reasoning_effort="low",
                temperature=temperature,
                max_completion_tokens=max_completion_tokens,
                timeout=timeout,
            )
            content = completion.choices[0].message.content
            parsed = _parse_structured_json(content)
            if parsed is not None:
                return parsed, model_name
            logger.warning("Groq model %s returned unparseable content", model_name)
        except Exception as exc:
            logger.warning("Groq model %s failed, trying fallback if available: %s", model_name, exc)

    return None, None


async def analyze_text_with_groq(text: str, statistical: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Run structured phrase-level AI detection using openai/gpt-oss-120b with 20b fallback."""
    ppl_info = statistical["metrics"].get("perplexity", {})
    ppl_val = ppl_info.get("value")
    ppl_display = f"{ppl_val:.2f}" if isinstance(ppl_val, (int, float)) else "unavailable"
    top10_val = ppl_info.get("top10Fraction")
    top10_display = f"{top10_val:.1%}" if isinstance(top10_val, (int, float)) else "unavailable"
    burst_cv = statistical["metrics"]["burstiness"].get("perplexityCv") or "unavailable"

    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert AI content detector. Evaluate writing style objectively and accurately, "
                "including short 40-150 word passages where LLMs often omit cliché transition words.\n"
                "AI indicators include: uniform/parallel sentence rhythm, generic motivational or encyclopedic framing, "
                "balanced triadic lists, polished abstract phrasing without concrete lived specifics, "
                "lack of personal voice/colloquial friction, and overly consistent formality.\n"
                "Human indicators include: irregular cadence, specific lived details, idiosyncratic phrasing, "
                "informal or fragmented rhythm, and unexpected word choices.\n"
                "Score llmAiScore independently on 0-100 based on linguistic evidence, and return exact verbatim "
                "substrings from the input text in highlights."
            ),
        },
        {
            "role": "user",
            "content": (
                f'Analyze this text for AI generation indicators:\n\n"{text[:3000]}"\n\n'
                "Raw local distilgpt2 measurements (for reference only; make an independent linguistic judgment):\n"
                f"- In-context token perplexity (distilgpt2): {ppl_display}\n"
                f"- Top-10 next-token rate: {top10_display}\n"
                f"- Perplexity coefficient of variation: {burst_cv}\n"
                f"- Regex AI cliché phrases detected: {statistical['metrics']['patterns']['patternsFound']}\n\n"
                "Provide llmAiScore (0-100), a concise 2-3 sentence reason, and phrase-level highlights "
                "with severity (high, medium, or low)."
            ),
        },
    ]

    return await call_groq_with_fallback(
        messages=messages,
        response_format=TEXT_DETECTION_RESPONSE_FORMAT,
    )


async def run_text_detection_pipeline(
    text: str,
    *,
    original_text: Optional[str] = None,
    methodology_note: str = "Combined local distilgpt2 statistical + Groq AI analysis. Results are probabilistic, not definitive.",
) -> Dict[str, Any]:
    """Execute local distilgpt2 statistical analysis + Groq structured output and build backward-compatible response."""
    statistical = await asyncio.to_thread(analyze_text, text)
    llm_data, model_used = await analyze_text_with_groq(text, statistical)

    stat_weight = 0.4
    llm_weight = 0.6

    stat_ai_score = statistical["scores"]["aiScore"]
    if llm_data and "llmAiScore" in llm_data:
        llm_score = max(0.0, min(100.0, float(llm_data["llmAiScore"])))
        final_ai_score = round(stat_ai_score * stat_weight + llm_score * llm_weight)
        final_human_score = 100 - final_ai_score
        agreement = 100 - abs(stat_ai_score - llm_score)
        confidence = round((agreement + abs(final_ai_score - 50)) / 2)
    else:
        llm_score = None
        final_ai_score = stat_ai_score
        final_human_score = statistical["scores"]["humanScore"]
        confidence = statistical["scores"]["confidence"]

    verdict = "ai" if final_ai_score >= 50 else "human"
    confidence = max(0, min(95, confidence))

    reason = (
        llm_data.get("reason")
        if llm_data and llm_data.get("reason")
        else (
            f"Local statistical analysis indicates {'AI-generated' if verdict == 'ai' else 'human-written'} "
            "content based on token perplexity and sentence burstiness."
        )
    )
    highlights = llm_data.get("highlights", []) if llm_data else []

    ppl_info = statistical["metrics"].get("perplexity", {})
    burst_info = statistical["metrics"]["burstiness"]

    return {
        "success": True,
        "verdict": verdict,
        "result": verdict,
        "confidence": confidence,
        "scores": {
            "ai": final_ai_score,
            "human": final_human_score,
        },
        "aiScore": final_ai_score,
        "humanScore": final_human_score,
        "reason": reason,
        "highlights": highlights,
        "methodology": {
            "statistical": {
                "aiScore": stat_ai_score,
                "perplexity": ppl_info.get("value"),
                "burstiness": burst_info["meaning"],
                "burstinessScore": burst_info["score"],
                "vocabulary": statistical["metrics"]["vocabulary"]["meaning"],
                "patternsFound": statistical["metrics"]["patterns"]["patternsFound"],
                "model": ppl_info.get("model", "distilgpt2"),
            },
            "llm": (
                {"aiScore": round(llm_score), "model": model_used}
                if llm_score is not None
                else None
            ),
            "note": methodology_note,
        },
        "originalText": original_text if original_text is not None else text,
    }
