from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.database.connection import get_db
from app.main import app
from app.middleware.auth import get_current_user_and_set_state
from app.utils import fact_checker


class _FakeAsyncSession:
    def add(self, _obj):
        return None

    async def commit(self):
        return None


def _setup_overrides():
    fake_user = SimpleNamespace(
        id="fakenews-test-user",
        subscription_status="free",
        subscription_tier="free",
    )

    async def override_user():
        return fake_user

    async def override_db():
        yield _FakeAsyncSession()

    app.dependency_overrides[get_current_user_and_set_state] = override_user
    app.dependency_overrides[get_db] = override_db


def test_fakenews_uses_google_fact_check_when_available():
    _setup_overrides()
    fake_claims = [
        {
            "text": "Sample claim",
            "claimReview": [
                {
                    "textualRating": "False",
                    "publisher": {"name": "Snopes"},
                    "url": "https://www.snopes.com/fact-check/sample/",
                }
            ],
        }
    ]
    fake_llm = {
        "groundedVerdict": "refuted",
        "verdict": "false",
        "credibilityScore": 10,
        "reason": "Snopes rated this claim False.",
        "sources": ["https://www.snopes.com/fact-check/sample/"],
        "flags": ["Refuted by fact-checker"],
    }

    try:
        with (
            patch.object(
                fact_checker, "_fetch_google_fact_checks", new=AsyncMock(return_value=fake_claims)
            ),
            patch.object(fact_checker, "_duckduckgo_search_sync") as ddg_mock,
            patch.object(
                fact_checker,
                "call_groq_with_fallback",
                new=AsyncMock(return_value=(fake_llm, "openai/gpt-oss-120b")),
            ),
        ):
            client = TestClient(app)
            resp = client.post("/api/detect/fakenews", json={"claim": "Sample claim"})
            assert resp.status_code == 200
            body = resp.json()
            assert body["verdict"] == "false"
            assert body["groundedVerdict"] == "refuted"
            assert body["credibilityScore"] == 10
            assert body["factChecks"][0]["publisher"] == "Snopes"
            assert ddg_mock.call_count == 0
    finally:
        app.dependency_overrides.clear()


def test_fakenews_falls_back_to_duckduckgo_and_wikipedia_when_fact_check_empty():
    _setup_overrides()
    ddg_snippets = [
        {
            "title": "Python 3.14 Release Notes",
            "publisher": "docs.python.org",
            "snippet": "Python 3.14.0 was released in October 2025.",
            "rating": "Web Context",
            "url": "https://docs.python.org/3.14/whatsnew/3.14.html",
        }
    ]
    wiki_snippets = [
        {
            "title": "History of Python",
            "publisher": "Wikipedia: History of Python",
            "snippet": "Python 3.14 was released in October 2025.",
            "rating": "Wikipedia Context",
            "url": "https://en.wikipedia.org/wiki/History_of_Python",
        }
    ]
    fake_llm = {
        "groundedVerdict": "supported",
        "verdict": "true",
        "credibilityScore": 92,
        "reason": "Official Python documentation confirms Python 3.14 was released in October 2025.",
        "sources": ["https://docs.python.org/3.14/whatsnew/3.14.html"],
        "flags": [],
    }

    try:
        with (
            patch.object(
                fact_checker, "_fetch_google_fact_checks", new=AsyncMock(return_value=[])
            ),
            patch.object(fact_checker, "_duckduckgo_search_sync", return_value=ddg_snippets),
            patch.object(
                fact_checker, "_fetch_wikipedia_snippets", new=AsyncMock(return_value=wiki_snippets)
            ),
            patch.object(
                fact_checker,
                "call_groq_with_fallback",
                new=AsyncMock(return_value=(fake_llm, "openai/gpt-oss-120b")),
            ),
        ):
            client = TestClient(app)
            resp = client.post(
                "/api/detect/fakenews",
                json={"claim": "Python 3.14 was released in October 2025"},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["verdict"] == "true"
            assert body["groundedVerdict"] == "supported"
            assert body["credibilityScore"] == 92
            assert "https://docs.python.org/3.14/whatsnew/3.14.html" in body["sources"]
            assert "https://en.wikipedia.org/wiki/History_of_Python" in body["sources"]
            assert len(body["factChecks"]) == 2
            assert body["factChecks"][0]["url"] == "https://docs.python.org/3.14/whatsnew/3.14.html"
    finally:
        app.dependency_overrides.clear()
