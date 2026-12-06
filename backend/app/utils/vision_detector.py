import asyncio
import base64
import hashlib
import json
import logging
import os
import shutil
import subprocess
import tempfile
import time
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
from fastapi import HTTPException

from app.config.settings import settings
from app.utils.llm_text_detector import get_groq_client
from app.utils.parse_ai import parse_ai_response

logger = logging.getLogger(__name__)

GROQ_VISION_MODEL = "qwen/qwen3.8-27b"
GEMINI_VISION_MODEL = "gemini-3.8-flash"

_CACHE_TTL_SECONDS = 24 * 60 * 60
_CACHE_MAX_ENTRIES = 512
_MAX_REMOTE_VIDEO_BYTES = 25 * 1024 * 1024

IMAGE_ANALYSIS_JSON_SCHEMA: Dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "image_deepfake_analysis",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "aiScore": {"type": "number"},
                "explanation": {"type": "string"},
                "indicators": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": {"type": "string"},
                            "detail": {"type": "string"},
                            "type": {"type": "string", "enum": ["suspicious", "normal"]},
                        },
                        "required": ["label", "detail", "type"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["aiScore", "explanation", "indicators"],
            "additionalProperties": False,
        },
    },
}

VIDEO_FRAME_JSON_SCHEMA: Dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "video_frame_deepfake_analysis",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "aiScore": {"type": "number"},
                "humanScore": {"type": "number"},
                "isAI": {"type": "boolean"},
            },
            "required": ["aiScore", "humanScore", "isAI"],
            "additionalProperties": False,
        },
    },
}

_GEMINI_IMAGE_SCHEMA: Dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "aiScore": {"type": "NUMBER"},
        "explanation": {"type": "STRING"},
        "indicators": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "label": {"type": "STRING"},
                    "detail": {"type": "STRING"},
                    "type": {"type": "STRING", "enum": ["suspicious", "normal"]},
                },
                "required": ["label", "detail", "type"],
            },
        },
    },
    "required": ["aiScore", "explanation", "indicators"],
}

_GEMINI_VIDEO_FRAME_SCHEMA: Dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "aiScore": {"type": "NUMBER"},
        "humanScore": {"type": "NUMBER"},
        "isAI": {"type": "BOOLEAN"},
    },
    "required": ["aiScore", "humanScore", "isAI"],
}


class SightengineQuotaCache:
    """In-memory TTL cache and UTC daily quota guard for Sightengine's 500/day free tier."""

    def __init__(self, ttl_seconds: int = _CACHE_TTL_SECONDS, max_entries: int = _CACHE_MAX_ENTRIES):
        self._ttl_seconds = ttl_seconds
        self._max_entries = max_entries
        self._cache: OrderedDict[str, Tuple[float, Any]] = OrderedDict()
        self._quota_date: str = ""
        self._daily_calls: int = 0
        self._lock = asyncio.Lock()

    @staticmethod
    def _today_utc() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def reset(self) -> None:
        self._cache.clear()
        self._quota_date = ""
        self._daily_calls = 0

    def is_configured(self) -> bool:
        return bool(
            settings.sightengine_user
            and settings.sightengine_user.strip()
            and settings.sightengine_secret
            and settings.sightengine_secret.strip()
        )

    async def get_cached(self, cache_key: str) -> Tuple[bool, Any]:
        async with self._lock:
            item = self._cache.get(cache_key)
            if item is None:
                return False, None
            expires_at, value = item
            if time.monotonic() > expires_at:
                self._cache.pop(cache_key, None)
                return False, None
            self._cache.move_to_end(cache_key)
            return True, value

    async def set_cached(self, cache_key: str, value: Any) -> None:
        async with self._lock:
            self._cache[cache_key] = (time.monotonic() + self._ttl_seconds, value)
            self._cache.move_to_end(cache_key)
            while len(self._cache) > self._max_entries:
                self._cache.popitem(last=False)

    async def acquire_quota(self) -> bool:
        async with self._lock:
            today = self._today_utc()
            if self._quota_date != today:
                self._quota_date = today
                self._daily_calls = 0
            limit = max(0, int(settings.sightengine_daily_limit))
            if self._daily_calls >= limit:
                return False
            self._daily_calls += 1
            return True

    async def get_daily_count(self) -> int:
        async with self._lock:
            if self._quota_date != self._today_utc():
                return 0
            return self._daily_calls


sightengine_guard = SightengineQuotaCache()


def _parse_json_dict(raw_text: Optional[str]) -> Optional[Dict[str, Any]]:
    if not raw_text:
        return None
    try:
        parsed = json.loads(raw_text)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    fallback = parse_ai_response(raw_text)
    return fallback if isinstance(fallback, dict) else None


def _clamp_score(value: Any, default: int = 50) -> int:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if 0.0 < num < 1.0:
        num *= 100.0
    return max(0, min(100, round(num)))


async def _call_sightengine_image(
    image_bytes: bytes,
    filename: str,
    mime_type: str,
) -> Optional[int]:
    """Query Sightengine genai image endpoint if configured, cached, and within daily quota."""
    if not sightengine_guard.is_configured():
        return None

    digest = hashlib.sha256(image_bytes).hexdigest()
    cache_key = f"img:{digest}"
    hit, cached_score = await sightengine_guard.get_cached(cache_key)
    if hit:
        return cached_score

    if not await sightengine_guard.acquire_quota():
        logger.warning("Sightengine daily free-tier quota reached; falling back to VLM score.")
        return None

    try:
        async with httpx.AsyncClient() as client:
            files = {"media": (filename or "image.jpg", image_bytes, mime_type or "image/jpeg")}
            data = {
                "models": "genai",
                "api_user": settings.sightengine_user,
                "api_secret": settings.sightengine_secret,
            }
            resp = await client.post(
                "https://api.sightengine.com/1.0/check.json",
                data=data,
                files=files,
                timeout=30.0,
            )
            if resp.status_code != 200:
                logger.warning("Sightengine image API returned HTTP %s", resp.status_code)
                return None
            payload = resp.json()
            if payload.get("status") == "failure" or "type" not in payload:
                logger.warning("Sightengine image API failure payload: %s", payload.get("error"))
                return None
            ai_prob = float(payload.get("type", {}).get("ai_generated", 0.0))
            score = max(0, min(100, round(ai_prob * 100)))
            await sightengine_guard.set_cached(cache_key, score)
            return score
    except Exception as exc:
        logger.warning("Sightengine image request failed; falling back to VLM score: %s", exc)
        return None


async def _call_sightengine_video_url(url: str) -> Optional[List[Dict[str, Any]]]:
    """Query Sightengine video check-sync endpoint if configured, cached, and within daily quota."""
    if not sightengine_guard.is_configured():
        return None

    cache_key = f"vid:{hashlib.sha256(url.encode('utf-8')).hexdigest()}"
    hit, cached_frames = await sightengine_guard.get_cached(cache_key)
    if hit:
        return cached_frames

    if not await sightengine_guard.acquire_quota():
        logger.warning("Sightengine daily free-tier quota reached for video URL.")
        return None

    try:
        async with httpx.AsyncClient() as client:
            params = {
                "stream_url": url,
                "models": "genai",
                "api_user": settings.sightengine_user,
                "api_secret": settings.sightengine_secret,
            }
            resp = await client.get(
                "https://api.sightengine.com/1.0/video/check-sync.json",
                params=params,
                timeout=60.0,
            )
            if resp.status_code != 200:
                logger.warning("Sightengine video API returned HTTP %s", resp.status_code)
                return None
            payload = resp.json()
            if payload.get("status") == "failure":
                logger.warning("Sightengine video API failure payload: %s", payload.get("error"))
                return None
            frames = payload.get("frames", [])
            results: List[Dict[str, Any]] = []
            for frame in frames:
                ai_gen = float(frame.get("type", {}).get("ai_generated", 0.0))
                ai_score = max(0, min(100, round(ai_gen * 100)))
                results.append({
                    "aiScore": ai_score,
                    "humanScore": 100 - ai_score,
                    "isAI": ai_score >= 50,
                })
            if results:
                await sightengine_guard.set_cached(cache_key, results)
            return results or None
    except Exception as exc:
        logger.warning("Sightengine video URL request failed: %s", exc)
        return None


async def _call_groq_vision(
    base64_image: str,
    mime_type: str,
    prompt_text: str,
    response_format: Dict[str, Any],
    max_completion_tokens: int = 800,
) -> Optional[Dict[str, Any]]:
    client = get_groq_client()
    if client is None:
        return None

    try:
        completion = await client.chat.completions.create(
            model=GROQ_VISION_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{base64_image}"},
                        },
                        {"type": "text", "text": prompt_text},
                    ],
                }
            ],
            response_format=response_format,
            temperature=0.1,
            max_completion_tokens=max_completion_tokens,
            timeout=30.0,
        )
        return _parse_json_dict(completion.choices[0].message.content)
    except Exception as exc:
        logger.warning("Groq vision model %s failed: %s", GROQ_VISION_MODEL, exc)
        return None


async def _call_gemini_vision(
    base64_image: str,
    mime_type: str,
    prompt_text: str,
    response_schema: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    api_key = settings.gemini_api_key
    if not api_key or not api_key.strip():
        return None

    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_VISION_MODEL}:generateContent"
    )
    body = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"inline_data": {"mime_type": mime_type, "data": base64_image}},
                    {"text": prompt_text},
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
            "responseSchema": response_schema,
        },
    }

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                endpoint,
                params={"key": api_key},
                json=body,
                timeout=30.0,
            )
            if resp.status_code != 200:
                logger.warning("Gemini fallback returned HTTP %s: %s", resp.status_code, resp.text[:200])
                return None
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                return None
            parts = candidates[0].get("content", {}).get("parts") or []
            text_out = "".join(part.get("text", "") for part in parts if isinstance(part, dict))
            return _parse_json_dict(text_out)
    except Exception as exc:
        logger.warning("Gemini vision fallback %s failed: %s", GEMINI_VISION_MODEL, exc)
        return None


async def analyze_vision_with_fallback(
    base64_image: str,
    mime_type: str,
    prompt_text: str,
    groq_schema: Dict[str, Any],
    gemini_schema: Dict[str, Any],
    max_completion_tokens: int = 800,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Call Groq qwen/qwen3.8-27b with optional Google AI Studio gemini-3.8-flash fallback."""
    parsed = await _call_groq_vision(
        base64_image=base64_image,
        mime_type=mime_type,
        prompt_text=prompt_text,
        response_format=groq_schema,
        max_completion_tokens=max_completion_tokens,
    )
    if parsed is not None:
        return parsed, GROQ_VISION_MODEL

    gemini_parsed = await _call_gemini_vision(
        base64_image=base64_image,
        mime_type=mime_type,
        prompt_text=prompt_text,
        response_schema=gemini_schema,
    )
    if gemini_parsed is not None:
        return gemini_parsed, GEMINI_VISION_MODEL

    return None, None


async def analyze_image_bytes(
    image_bytes: bytes,
    filename: str = "image.jpg",
    mime_type: str = "image/jpeg",
    include_reason: bool = True,
) -> Dict[str, Any]:
    """Analyze an image using optional Sightengine (cached/quota-guarded) + VLM fallback."""
    safe_mime = mime_type or "image/jpeg"
    se_score = await _call_sightengine_image(image_bytes, filename, safe_mime)

    base64_image = base64.b64encode(image_bytes).decode("utf-8")
    se_hint = (
        f"Reference forensic detector AI score: {se_score}%.\n\n"
        if se_score is not None
        else "No external forensic pre-score is available; assess AI generation likelihood independently.\n\n"
    )
    prompt = (
        "Analyze this image for AI generation or deepfake artifacts "
        "(anatomical/hand/eye anomalies, skin/texture smoothing, lighting or background inconsistencies, "
        "garbled text, diffusion patterns).\n"
        f"{se_hint}"
        "Provide an integer aiScore (0-100), a concise 2-sentence explanation, and up to 4 visual indicators "
        "each labeled as 'suspicious' or 'normal'."
    )

    vlm_data, vlm_model = await analyze_vision_with_fallback(
        base64_image=base64_image,
        mime_type=safe_mime,
        prompt_text=prompt,
        groq_schema=IMAGE_ANALYSIS_JSON_SCHEMA,
        gemini_schema=_GEMINI_IMAGE_SCHEMA,
        max_completion_tokens=800,
    )

    if se_score is None and vlm_data is None:
        raise HTTPException(
            status_code=503,
            detail="Image detection unavailable: configure GROQ_API_KEY, GEMINI_API_KEY, or Sightengine credentials.",
        )

    if se_score is not None:
        ai_score = se_score
    else:
        ai_score = _clamp_score(vlm_data.get("aiScore") if vlm_data else 50)

    human_score = 100 - ai_score
    result_val = "ai" if ai_score >= 50 else "human"
    confidence = max(ai_score, human_score)

    explanation = ""
    indicators: List[Dict[str, Any]] = []
    if vlm_data:
        explanation = str(vlm_data.get("explanation") or "")
        raw_indicators = vlm_data.get("indicators") or []
        if isinstance(raw_indicators, list):
            indicators = raw_indicators

    if not explanation:
        source_label = "Sightengine" if se_score is not None else (vlm_model or "vision analysis")
        explanation = f"Visual assessment via {source_label} estimated {ai_score}% AI generation probability."

    payload: Dict[str, Any] = {
        "result": result_val,
        "confidence": confidence,
        "aiScore": ai_score,
        "humanScore": human_score,
        "explanation": explanation,
        "indicators": indicators,
    }
    if include_reason:
        payload["reason"] = f"AI generation probability: {ai_score}%"
    return payload


def _extract_frames_sync(video_bytes: bytes, filename: Optional[str]) -> List[bytes]:
    """Write video to temp dir, extract up to 6 scaled frames via ffmpeg, and always clean up temp dir."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg is not installed or not found on PATH")

    ext = os.path.splitext(filename or "input.mp4")[1] or ".mp4"
    if len(ext) > 10 or not ext.startswith("."):
        ext = ".mp4"

    temp_dir = tempfile.mkdtemp(prefix="unveil-")
    video_path = os.path.join(temp_dir, f"input{ext}")
    frames_dir = os.path.join(temp_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    try:
        with open(video_path, "wb") as f:
            f.write(video_bytes)

        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-i",
                video_path,
                "-vframes",
                "6",
                "-vf",
                "scale=640:-1",
                os.path.join(frames_dir, "frame-%d.jpg"),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        frame_files = sorted(f for f in os.listdir(frames_dir) if f.endswith(".jpg"))
        frames_bytes: List[bytes] = []
        for frame_file in frame_files:
            with open(os.path.join(frames_dir, frame_file), "rb") as f:
                frames_bytes.append(f.read())
        return frames_bytes
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def _normalize_frame_score(parsed: Dict[str, Any]) -> Dict[str, Any]:
    ai = float(parsed.get("aiScore", 0))
    human = float(parsed.get("humanScore", 0))
    if ai <= 1 and human <= 1 and (ai > 0 or human > 0):
        ai *= 100
        human *= 100
    is_ai = bool(parsed.get("isAI"))
    if is_ai:
        final_ai = max(ai, human)
        final_human = min(ai, human)
    else:
        final_human = max(ai, human)
        final_ai = min(ai, human)

    if final_ai + final_human == 0:
        final_ai = 90 if is_ai else 10
        final_human = 10 if is_ai else 90
    else:
        total = final_ai + final_human
        final_ai = round((final_ai / total) * 100)
        final_human = 100 - final_ai

    return {"aiScore": final_ai, "humanScore": final_human, "isAI": is_ai}


async def _score_video_frames(frames_bytes: List[bytes]) -> List[Dict[str, Any]]:
    frame_results: List[Dict[str, Any]] = []
    frame_prompt = (
        "Inspect this video frame for deepfake or AI video generation artifacts "
        "(face-swap blending seams, unnatural skin/eye flicker, warping, or synthetic textures). "
        "Provide aiScore (0-100), humanScore (0-100), and isAI (boolean)."
    )

    for frame_bytes in frames_bytes:
        base64_frame = base64.b64encode(frame_bytes).decode("utf-8")
        parsed, _ = await analyze_vision_with_fallback(
            base64_image=base64_frame,
            mime_type="image/jpeg",
            prompt_text=frame_prompt,
            groq_schema=VIDEO_FRAME_JSON_SCHEMA,
            gemini_schema=_GEMINI_VIDEO_FRAME_SCHEMA,
            max_completion_tokens=200,
        )
        if parsed:
            frame_results.append(_normalize_frame_score(parsed))
    return frame_results


async def analyze_video_input(
    video_bytes: Optional[bytes] = None,
    filename: Optional[str] = None,
    url: Optional[str] = None,
) -> Dict[str, Any]:
    """Analyze uploaded video via ffmpeg + VLM, or video URL via Sightengine (with VLM fallback)."""
    frame_results: List[Dict[str, Any]] = []

    if video_bytes is not None:
        try:
            frames_bytes = await asyncio.to_thread(_extract_frames_sync, video_bytes, filename)
            if frames_bytes:
                frame_results = await _score_video_frames(frames_bytes)
        except Exception as exc:
            logger.warning("Video frame extraction/scoring error: %s", exc)
    elif url:
        se_frames = await _call_sightengine_video_url(url)
        if se_frames:
            frame_results = se_frames
        elif shutil.which("ffmpeg"):
            # Fallback when Sightengine is unconfigured/quota-capped/failing: fetch direct stream and score via VLM.
            try:
                async with httpx.AsyncClient() as client:
                    resp = await client.get(url, timeout=30.0, follow_redirects=True)
                    if resp.status_code == 200 and len(resp.content) <= _MAX_REMOTE_VIDEO_BYTES:
                        frames_bytes = await asyncio.to_thread(
                            _extract_frames_sync, resp.content, "remote.mp4"
                        )
                        if frames_bytes:
                            frame_results = await _score_video_frames(frames_bytes)
            except Exception as exc:
                logger.warning("Remote video VLM fallback failed: %s", exc)

    if not frame_results:
        raise HTTPException(
            status_code=400,
            detail="Could not analyze video. Try a shorter clip under 30 seconds.",
        )

    avg_ai_score = sum(f["aiScore"] for f in frame_results) / len(frame_results)
    ai_frames_count = sum(1 for f in frame_results if f["isAI"])
    result_val = "ai" if avg_ai_score >= 50 else "human"
    confidence = max(avg_ai_score, 100 - avg_ai_score)

    return {
        "result": result_val,
        "confidence": round(confidence),
        "aiScore": round(avg_ai_score),
        "humanScore": round(100 - avg_ai_score),
        "reason": f"Analyzed {len(frame_results)} frames",
        "totalFrames": len(frame_results),
        "aiFrames": ai_frames_count,
    }
