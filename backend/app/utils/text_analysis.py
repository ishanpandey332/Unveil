import re
import math
from typing import Dict, List, Any

def get_text_stats(text: str) -> Dict[str, Any]:
    sentences = [s for s in re.split(r'[.!?]+', text) if s.strip()]
    words = [w for w in re.split(r'\s+', text) if w.strip()]
    unique_words = set([re.sub(r'[^a-z]', '', w.lower()) for w in words])
    
    return {
        "charCount": len(text),
        "wordCount": len(words),
        "sentenceCount": len(sentences),
        "avgWordsPerSentence": len(words) / len(sentences) if sentences else 0,
        "uniqueWordRatio": len(unique_words) / len(words) if words else 0,
        "avgWordLength": sum(len(w) for w in words) / len(words) if words else 0
    }

def calculate_burstiness(text: str) -> Dict[str, Any]:
    sentences = [s for s in re.split(r'[.!?]+', text) if s.strip()]
    if len(sentences) < 3:
        return {"score": 0.5, "variance": 0, "meaning": "insufficient_data"}
        
    lengths = [len(re.split(r'\s+', s)) for s in sentences]
    mean = sum(lengths) / len(lengths)
    variance = sum(math.pow(l - mean, 2) for l in lengths) / len(lengths)
    std_dev = math.sqrt(variance)
    cv = std_dev / mean if mean > 0 else 0
    
    score = min(1.0, cv / 0.5)
    
    meaning = "mixed"
    if score < 0.3:
        meaning = "uniform_ai_pattern"
    elif score > 0.6:
        meaning = "varied_human_pattern"
        
    return {
        "score": score,
        "variance": f"{variance:.2f}",
        "stdDev": f"{std_dev:.2f}",
        "coefficientOfVariation": f"{cv:.3f}",
        "meaning": meaning
    }

def calculate_vocabulary_diversity(text: str) -> Dict[str, Any]:
    words = [w for w in re.split(r'\s+', text.lower()) if len(w) > 2]
    unique_words = set([re.sub(r'[^a-z]', '', w) for w in words])
    
    if len(words) < 10:
        return {"score": 0.5, "ratio": 0, "meaning": "insufficient_data"}
        
    window_size = min(100, len(words))
    total_ttr = 0
    windows = 0
    
    for i in range(0, len(words) - window_size + 1, 50):
        window = words[i:i + window_size]
        unique_in_window = set([re.sub(r'[^a-z]', '', w) for w in window])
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
        "meaning": meaning
    }

def detect_ai_patterns(text: str) -> Dict[str, Any]:
    patterns = [
        { "regex": r'\b(In conclusion|To summarize|In summary|Overall)\b', "name": 'summary_phrases', "weight": 0.6 },
        { "regex": r'\b(It\'s important to note|It is worth noting|Notably)\b', "name": 'hedging_phrases', "weight": 0.7 },
        { "regex": r'\b(Furthermore|Moreover|Additionally|In addition)\b', "name": 'transition_words', "weight": 0.4 },
        { "regex": r'\b(delve|tapestry|multifaceted|paradigm|synergy|leverage)\b', "name": 'ai_favorite_words', "weight": 0.8 },
        { "regex": r'\b(As an AI|I cannot|I don\'t have personal)\b', "name": 'ai_self_reference', "weight": 1.0 },
        { "regex": r'\b(the (landscape|realm|world) of)\b', "name": 'ai_metaphors', "weight": 0.7 },
        { "regex": r'\b(plays a (crucial|vital|pivotal|key) role)\b', "name": 'ai_cliches', "weight": 0.6 },
        { "regex": r'\b(It\'s essential to|It is essential to|It\'s crucial to)\b', "name": 'prescriptive_phrases', "weight": 0.5 },
    ]
    
    found = []
    total_weight = 0
    
    for p in patterns:
        matches = re.findall(p["regex"], text, re.IGNORECASE)
        if matches:
            # Handle tuple matches from groups
            matches_str = [m[0] if isinstance(m, tuple) else m for m in matches]
            found.append({
                "pattern": p["name"],
                "count": len(matches),
                "examples": matches_str[:3],
                "weight": p["weight"]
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
        "meaning": meaning
    }

def analyze_sentence_starters(text: str) -> Dict[str, Any]:
    sentences = [s for s in re.split(r'[.!?]+', text) if len(s.strip()) > 5]
    if len(sentences) < 5:
        return {"score": 0.5, "meaning": "insufficient_data"}
        
    starters = []
    for s in sentences:
        words = re.split(r'\s+', s.strip())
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
        "meaning": meaning
    }

def analyze_text(text: str) -> Dict[str, Any]:
    stats = get_text_stats(text)
    burstiness = calculate_burstiness(text)
    vocabulary = calculate_vocabulary_diversity(text)
    patterns = detect_ai_patterns(text)
    starters = analyze_sentence_starters(text)
    
    weights = {
        "burstiness": 0.25,
        "vocabulary": 0.15,
        "patterns": 0.35,
        "starters": 0.25
    }
    
    human_score = (
        burstiness["score"] * weights["burstiness"] +
        vocabulary["score"] * weights["vocabulary"] +
        (1 - patterns["score"]) * weights["patterns"] +
        starters["score"] * weights["starters"]
    )
    
    ai_score = 1 - human_score
    
    return {
        "stats": stats,
        "metrics": {
            "burstiness": burstiness,
            "vocabulary": vocabulary,
            "patterns": patterns,
            "starters": starters
        },
        "scores": {
            "aiScore": round(ai_score * 100),
            "humanScore": round(human_score * 100),
            "confidence": round(abs(ai_score - 0.5) * 200)
        }
    }
