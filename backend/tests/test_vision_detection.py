import base64
import os
import tempfile
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.config.settings import settings
from app.database.connection import get_db
from app.main import app
from app.middleware.auth import get_current_user_and_set_state
from app.utils import vision_detector

# 1x1 valid PNG bytes
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


class _FakeAsyncSession:
    def add(self, _obj):
        return None

    async def commit(self):
        return None


def _setup_overrides():
    fake_user = SimpleNamespace(
        id="vision-test-user",
        subscription_status="free",
        subscription_tier="free",
    )

    async def override_user():
        return fake_user

    async def override_db():
        yield _FakeAsyncSession()

    app.dependency_overrides[get_current_user_and_set_state] = override_user
    app.dependency_overrides[get_db] = override_db


def test_image_detect_uses_qwen_and_skips_sightengine_when_unconfigured():
    _setup_overrides()
    vision_detector.sightengine_guard.reset()

    groq_calls = []

    async def fake_groq_create(**kwargs):
        groq_calls.append(kwargs)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content='{"aiScore": 84, "explanation": "Synthetic skin smoothing detected.", "indicators": [{"label": "Smooth skin", "detail": "Unnatural texture.", "type": "suspicious"}]}'
                    )
                )
            ]
        )

    fake_groq_client = MagicMock()
    fake_groq_client.chat.completions.create = AsyncMock(side_effect=fake_groq_create)

    try:
        with (
            patch.object(settings, "sightengine_user", None),
            patch.object(settings, "sightengine_secret", None),
            patch.object(vision_detector, "get_groq_client", return_value=fake_groq_client),
            patch.object(httpx_post := MagicMock(), "__call__"),
        ):
            client = TestClient(app)
            resp = client.post(
                "/api/detect/image",
                files={"image": ("sample.png", TINY_PNG, "image/png")},
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["result"] == "ai"
            assert data["aiScore"] == 84
            assert data["humanScore"] == 16
            assert data["confidence"] == 84
            assert data["explanation"] == "Synthetic skin smoothing detected."
            assert len(data["indicators"]) == 1
            assert groq_calls[0]["model"] == "qwen/qwen3.8-27b"
            assert groq_calls[0]["response_format"]["type"] == "json_schema"
            assert groq_calls[0]["response_format"]["json_schema"]["strict"] is True
            assert httpx_post.call_count == 0
    finally:
        app.dependency_overrides.clear()


def test_image_sightengine_cache_quota_and_fallback_to_gemini():
    _setup_overrides()
    vision_detector.sightengine_guard.reset()

    se_post_calls = 0
    gemini_post_calls = 0

    class _FakeHttpResponse:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload
            self.text = str(payload)

        def json(self):
            return self._payload

    async def fake_httpx_post(self, url, **kwargs):
        nonlocal se_post_calls, gemini_post_calls
        if "sightengine.com" in url:
            se_post_calls += 1
            return _FakeHttpResponse(200, {"status": "success", "type": {"ai_generated": 0.91}})
        if "generativelanguage.googleapis.com" in url:
            gemini_post_calls += 1
            assert "gemini-3.8-flash" in url
            return _FakeHttpResponse(
                200,
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": '{"aiScore": 77, "explanation": "Gemini fallback detected diffusion noise.", "indicators": [{"label": "Texture", "detail": "High-frequency artifact.", "type": "suspicious"}]}'
                                    }
                                ]
                            }
                        }
                    ]
                },
            )
        raise AssertionError(f"Unexpected POST URL: {url}")

    fake_groq_client = MagicMock()
    fake_groq_client.chat.completions.create = AsyncMock(side_effect=RuntimeError("Groq down"))

    try:
        with (
            patch.object(settings, "sightengine_user", "test-user"),
            patch.object(settings, "sightengine_secret", "test-secret"),
            patch.object(settings, "sightengine_daily_limit", 1),
            patch.object(settings, "gemini_api_key", "test-gemini-key"),
            patch.object(vision_detector, "get_groq_client", return_value=fake_groq_client),
            patch("httpx.AsyncClient.post", new=fake_httpx_post),
        ):
            client = TestClient(app)

            # 1st image: calls Sightengine once (quota=1/1), falls back to Gemini for explanation
            r1 = client.post(
                "/api/detect/image",
                files={"image": ("a.png", TINY_PNG, "image/png")},
            )
            assert r1.status_code == 200
            assert r1.json()["aiScore"] == 91
            assert "Gemini fallback" in r1.json()["explanation"]
            assert se_post_calls == 1

            # 2nd identical image via /image-url: served from SHA-256 cache (still only 1 Sightengine call!)
            b64_png = base64.b64encode(TINY_PNG).decode("utf-8")
            r2 = client.post(
                "/api/detect/image-url",
                json={"base64": b64_png, "mimeType": "image/png", "filename": "a.png"},
            )
            assert r2.status_code == 200
            assert r2.json()["aiScore"] == 91
            assert se_post_calls == 1

            # 3rd distinct image: daily quota (1/1) exhausted -> skips Sightengine and uses Gemini VLM score (77)
            distinct_bytes = TINY_PNG + b"\x00"
            r3 = client.post(
                "/api/detect/image",
                files={"image": ("b.png", distinct_bytes, "image/png")},
            )
            assert r3.status_code == 200
            assert r3.json()["aiScore"] == 77
            assert se_post_calls == 1
            assert gemini_post_calls == 3
    finally:
        app.dependency_overrides.clear()


def test_video_detect_extracts_frames_and_cleans_up_temp_dir():
    _setup_overrides()
    vision_detector.sightengine_guard.reset()

    created_temp_dirs = []
    real_mkdtemp = tempfile.mkdtemp

    def tracking_mkdtemp(*args, **kwargs):
        d = real_mkdtemp(*args, **kwargs)
        created_temp_dirs.append(d)
        return d

    def fake_ffmpeg_run(cmd, **_kwargs):
        # cmd[-1] is ".../frames/frame-%d.jpg"
        pattern = cmd[-1]
        frames_dir = os.path.dirname(pattern)
        for idx in (1, 2):
            with open(os.path.join(frames_dir, f"frame-{idx}.jpg"), "wb") as f:
                f.write(TINY_PNG)
        return SimpleNamespace(returncode=0)

    groq_models = []

    async def fake_groq_create(**kwargs):
        groq_models.append(kwargs["model"])
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content='{"aiScore": 80, "humanScore": 20, "isAI": true}'
                    )
                )
            ]
        )

    fake_groq_client = MagicMock()
    fake_groq_client.chat.completions.create = AsyncMock(side_effect=fake_groq_create)

    try:
        with (
            patch("shutil.which", return_value="C:/fake/ffmpeg.exe"),
            patch("tempfile.mkdtemp", side_effect=tracking_mkdtemp),
            patch("subprocess.run", side_effect=fake_ffmpeg_run),
            patch.object(vision_detector, "get_groq_client", return_value=fake_groq_client),
        ):
            client = TestClient(app)
            resp = client.post(
                "/api/detect/video",
                files={"video": ("clip.mp4", b"fake-mp4-bytes", "video/mp4")},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["result"] == "ai"
            assert body["aiScore"] == 80
            assert body["humanScore"] == 20
            assert body["totalFrames"] == 2
            assert body["aiFrames"] == 2
            assert groq_models == ["qwen/qwen3.8-27b", "qwen/qwen3.8-27b"]

        # Verify temp directory and extracted frames were cleaned up after scoring
        assert len(created_temp_dirs) == 1
        assert not os.path.exists(created_temp_dirs[0])
    finally:
        app.dependency_overrides.clear()
