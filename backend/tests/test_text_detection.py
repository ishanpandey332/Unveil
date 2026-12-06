from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.middleware.auth import get_current_user_and_set_state
from app.database.connection import get_db
from app.utils import llm_text_detector, text_analysis


SAMPLE_TEXT = (
    "In conclusion, it is important to note that artificial intelligence plays a pivotal role "
    "in reshaping modern software workflows. Furthermore, organizations can leverage these "
    "multifaceted paradigms to streamline repetitive tasks. Overall, this transformation "
    "delivers consistent and scalable outcomes across diverse industries."
)


class _FakeAsyncSession:
    def add(self, _obj):
        return None

    async def commit(self):
        return None


def test_call_groq_with_fallback_uses_20b_when_120b_fails():
    import asyncio

    calls = []

    async def fake_create(**kwargs):
        calls.append(kwargs["model"])
        if kwargs["model"] == "openai/gpt-oss-120b":
            raise RuntimeError("120b unavailable")
        payload = '{"llmAiScore": 88, "reason": "Uniform phrasing.", "highlights": [{"phrase": "In conclusion", "reason": "AI transition", "severity": "medium"}]}'
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=payload))]
        )

    fake_client = MagicMock()
    fake_client.chat.completions.create = AsyncMock(side_effect=fake_create)

    with patch.object(llm_text_detector, "get_groq_client", return_value=fake_client):
        loop = asyncio.new_event_loop()
        try:
            data, model_used = loop.run_until_complete(
                llm_text_detector.call_groq_with_fallback(
                    messages=[{"role": "user", "content": "test"}],
                    response_format=llm_text_detector.TEXT_DETECTION_RESPONSE_FORMAT,
                )
            )
        finally:
            loop.close()

    assert calls == ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    assert model_used == "openai/gpt-oss-20b"
    assert data["llmAiScore"] == 88
    assert len(data["highlights"]) == 1


def test_detect_text_endpoints_backward_compatible_schema():
    fake_user = SimpleNamespace(
        id="test-user-id",
        subscription_status="free",
        subscription_tier="free",
    )

    async def override_user():
        return fake_user

    async def override_db():
        yield _FakeAsyncSession()

    app.dependency_overrides[get_current_user_and_set_state] = override_user
    app.dependency_overrides[get_db] = override_db

    fake_stat = {
        "stats": {"charCount": len(SAMPLE_TEXT), "wordCount": 38, "sentenceCount": 3},
        "metrics": {
            "perplexity": {
                "value": 18.5,
                "sentenceStd": 2.1,
                "sentenceCv": 0.11,
                "model": "distilgpt2",
                "available": True,
            },
            "burstiness": {"score": 0.25, "meaning": "uniform_ai_pattern"},
            "vocabulary": {"score": 0.5, "meaning": "normal"},
            "patterns": {"score": 0.7, "patternsFound": 3},
            "starters": {"score": 0.5, "meaning": "insufficient_data"},
        },
        "scores": {"aiScore": 78, "humanScore": 22, "confidence": 56},
    }
    fake_llm = {
        "llmAiScore": 85,
        "reason": "Formulaic transitions and uniform structure indicate AI generation.",
        "highlights": [
            {"phrase": "In conclusion", "reason": "Generic summary marker", "severity": "medium"}
        ],
    }

    try:
        with (
            patch.object(llm_text_detector, "analyze_text", return_value=fake_stat),
            patch.object(
                llm_text_detector,
                "analyze_text_with_groq",
                new=AsyncMock(return_value=(fake_llm, "openai/gpt-oss-120b")),
            ),
        ):
            client = TestClient(app)
            for path in ("/api/detect/text", "/api/v1/detect/text"):
                resp = client.post(path, json={"text": SAMPLE_TEXT})
                assert resp.status_code == 200
                body = resp.json()

                # New / v1 API contract fields
                assert body["success"] is True
                assert body["verdict"] in ("ai", "human")
                assert isinstance(body["confidence"], (int, float))
                assert set(body["scores"].keys()) == {"ai", "human"}
                assert body["scores"]["ai"] + body["scores"]["human"] == 100

                # Legacy React frontend & Chrome extension fields
                assert body["result"] == body["verdict"]
                assert body["aiScore"] == body["scores"]["ai"]
                assert body["humanScore"] == body["scores"]["human"]
                assert isinstance(body["reason"], str) and body["reason"]
                assert isinstance(body["highlights"], list)
                assert body["methodology"]["statistical"]["model"] == "distilgpt2"
                assert body["methodology"]["statistical"]["perplexity"] == 18.5
                assert body["methodology"]["llm"]["model"] == "openai/gpt-oss-120b"
                assert body["originalText"] == SAMPLE_TEXT
    finally:
        app.dependency_overrides.clear()
