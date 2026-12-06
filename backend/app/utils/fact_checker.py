import asyncio
import logging
import re
from typing import Any, Dict, List
from urllib.parse import quote, urlparse

import httpx

from app.config.settings import settings
from app.utils.llm_text_detector import FAKENEWS_RESPONSE_FORMAT, call_groq_with_fallback

logger = logging.getLogger(__name__)

_WIKIPEDIA_HEADERS = {
    "User-Agent": "UnveilFactChecker/1.0 (https://github.com/ishanpandey332/Unveil)"
}

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "by", "for", "from",
    "has", "have", "he", "her", "his", "in", "is", "it", "its", "of", "on",
    "or", "she", "that", "the", "their", "they", "this", "to", "was", "were",
    "which", "who", "will", "with", "official", "support",
}


def _extract_search_query(claim: str, max_terms: int = 6) -> str:
    """Condense a long natural-language claim into concise search keywords."""
    tokens = re.findall(r"[A-Za-z0-9.\-]+", claim)
    salient = [t for t in tokens if t.lower() not in _STOPWORDS and len(t) > 1]
    if not salient:
        salient = tokens
    return " ".join(salient[:max_terms])


async def _fetch_google_fact_checks(claim: str) -> List[Dict[str, Any]]:
    """Query Google Fact Check Tools API when GOOGLE_FACT_CHECK_KEY is configured."""
    api_key = settings.google_fact_check_key
    if not api_key or not api_key.strip():
        return []

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                "https://factchecktools.googleapis.com/v1alpha1/claims:search",
                params={
                    "query": claim,
                    "key": api_key,
                    "languageCode": "en",
                },
                timeout=15.0,
            )
            if resp.status_code != 200:
                logger.warning("Google Fact Check API returned HTTP %s", resp.status_code)
                return []
            return resp.json().get("claims", []) or []
    except Exception as exc:
        logger.warning("Google Fact Check lookup failed: %s", exc)
        return []


def _duckduckgo_search_sync(claim: str, max_results: int = 5) -> List[Dict[str, str]]:
    """Run synchronous DuckDuckGo text + news search via ddgs (or duckduckgo_search)."""
    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            logger.warning("Neither ddgs nor duckduckgo_search is installed.")
            return []

    snippets: List[Dict[str, str]] = []
    seen_urls = set()

    def _add_item(title: str, body: str, url: str, rating: str) -> None:
        if not url or url in seen_urls:
            return
        seen_urls.add(url)
        domain = urlparse(url).netloc.replace("www.", "") or title or "Web Source"
        snippets.append({
            "title": title or domain,
            "publisher": domain,
            "snippet": (body or title or "").strip(),
            "rating": rating,
            "url": url,
        })

    kw5 = _extract_search_query(claim, max_terms=5)
    kw3 = _extract_search_query(claim, max_terms=3)
    queries: List[str] = []
    for q in (claim, kw5, kw3):
        if q and q not in queries:
            queries.append(q)

    for query in queries:
        if len(snippets) >= max_results:
            break
        try:
            with DDGS() as ddgs:
                for item in ddgs.text(query, max_results=max_results) or []:
                    _add_item(
                        title=str(item.get("title") or ""),
                        body=str(item.get("body") or ""),
                        url=str(item.get("href") or item.get("url") or ""),
                        rating="Web Context",
                    )
        except Exception as exc:
            logger.warning("DuckDuckGo text search failed for %r: %s", query, exc)

    if len(snippets) < 3:
        salient_terms = {t.lower() for t in kw5.split() if len(t) > 2}
        for query in reversed(queries):
            try:
                with DDGS() as ddgs:
                    for item in ddgs.news(query, max_results=4) or []:
                        title_str = str(item.get("title") or "")
                        body_str = str(item.get("body") or "")
                        combined_lower = f"{title_str} {body_str}".lower()
                        if salient_terms and not any(t in combined_lower for t in salient_terms):
                            continue
                        _add_item(
                            title=title_str,
                            body=body_str,
                            url=str(item.get("url") or item.get("href") or ""),
                            rating="News Context",
                        )
                if snippets:
                    break
            except Exception as exc:
                logger.warning("DuckDuckGo news search failed for %r: %s", query, exc)

    return snippets[:max_results]


async def _fetch_wikipedia_snippets(claim: str, limit: int = 3) -> List[Dict[str, str]]:
    """Fallback to Wikipedia search + REST summary API for contextual evidence."""
    snippets: List[Dict[str, str]] = []
    search_query = _extract_search_query(claim, max_terms=6) or claim
    try:
        async with httpx.AsyncClient(headers=_WIKIPEDIA_HEADERS) as client:
            search_resp = await client.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": search_query,
                    "format": "json",
                    "srlimit": limit,
                },
                timeout=10.0,
            )
            if search_resp.status_code != 200:
                return []

            hits = search_resp.json().get("query", {}).get("search", []) or []
            for hit in hits[:limit]:
                title = hit.get("title")
                if not title:
                    continue
                hit_snippet = re.sub(r"<[^>]+>", "", str(hit.get("snippet") or "")).strip()
                encoded_title = quote(title.replace(" ", "_"), safe="")
                page_url = f"https://en.wikipedia.org/wiki/{encoded_title}"
                extract = ""

                sum_resp = await client.get(
                    f"https://en.wikipedia.org/api/rest_v1/page/summary/{encoded_title}",
                    timeout=10.0,
                )
                if sum_resp.status_code == 200:
                    summary = sum_resp.json()
                    extract = (summary.get("extract") or "").strip()
                    page_url = (
                        summary.get("content_urls", {}).get("desktop", {}).get("page")
                        or page_url
                    )

                combined_snippet = (
                    f"{hit_snippet} ... {extract}".strip(" .")
                    if hit_snippet and hit_snippet not in extract
                    else (extract or hit_snippet)
                )
                if combined_snippet:
                    snippets.append({
                        "title": title,
                        "publisher": f"Wikipedia: {title}",
                        "snippet": combined_snippet[:400],
                        "rating": "Wikipedia Context",
                        "url": page_url,
                    })
    except Exception as exc:
        logger.warning("Wikipedia REST API fallback failed: %s", exc)

    return snippets


def _normalize_verdicts(data: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure groundedVerdict (supported/refuted/unverifiable) and frontend verdict align cleanly."""
    grounded = str(data.get("groundedVerdict") or "").lower().strip()
    verdict = str(data.get("verdict") or "").lower().strip()

    if grounded not in ("supported", "refuted", "unverifiable"):
        if verdict == "true":
            grounded = "supported"
        elif verdict in ("false", "misleading"):
            grounded = "refuted"
        else:
            grounded = "unverifiable"

    if verdict not in ("true", "false", "misleading", "unverified"):
        verdict = {
            "supported": "true",
            "refuted": "false",
            "unverifiable": "unverified",
        }[grounded]

    if grounded == "supported" and verdict == "unverified":
        verdict = "true"
    elif grounded == "refuted" and verdict == "unverified":
        verdict = "false"
    elif grounded == "unverifiable":
        verdict = "unverified"

    data["groundedVerdict"] = grounded
    data["verdict"] = verdict
    return data


async def verify_claim_pipeline(claim: str) -> Dict[str, Any]:
    """Verify a claim using Google Fact Check first, falling back to DuckDuckGo/Wikipedia + Groq."""
    fact_check_results = await _fetch_google_fact_checks(claim)

    fact_checks: List[Dict[str, Any]] = []
    evidence_urls: List[str] = []
    evidence_lines: List[str] = []

    if fact_check_results:
        for item in fact_check_results[:3]:
            review = (item.get("claimReview") or [{}])[0]
            url = str(review.get("url") or "")
            publisher = str(review.get("publisher", {}).get("name") or "Unknown")
            rating = str(review.get("textualRating") or "Unknown")
            claim_text = str(item.get("text") or "")

            fact_checks.append({
                "claim": claim_text,
                "rating": rating,
                "publisher": publisher,
                "url": url,
            })
            if url:
                evidence_urls.append(url)
            evidence_lines.append(
                f'- FactCheck ({publisher}, rating="{rating}", url={url or "N/A"}): "{claim_text}"'
            )
        evidence_header = "Google Fact Check results:"
    else:
        web_snippets = await asyncio.to_thread(_duckduckgo_search_sync, claim, 5)
        if len(web_snippets) < 2:
            wiki_snippets = await _fetch_wikipedia_snippets(claim, limit=3)
            seen = {s["url"] for s in web_snippets}
            for w in wiki_snippets:
                if w["url"] not in seen:
                    web_snippets.append(w)
                    seen.add(w["url"])

        for s in web_snippets[:5]:
            url = s["url"]
            if url:
                evidence_urls.append(url)
            fact_checks.append({
                "claim": s["snippet"][:220],
                "rating": s["rating"],
                "publisher": s["publisher"],
                "url": url,
            })
            evidence_lines.append(
                f'- [{s["title"]}]({url}): {s["snippet"][:500]}'
            )
        evidence_header = "Google Fact Check returned 0 results. Live web/encyclopedia context retrieved:"

    evidence_block = "\n".join(evidence_lines) if evidence_lines else "No external fact checks or web snippets found."

    data, model_used = await call_groq_with_fallback(
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a fact-checking analyst. Evaluate the claim strictly against the provided live evidence snippets.\n"
                    "IMPORTANT: Treat the retrieved live URLs and snippets as real-time web evidence from today; "
                    "do NOT dismiss authoritative domains (e.g. python.org, docs.python.org, wikipedia.org, major news outlets) "
                    "as fabricated simply because a date is after your training cutoff, and ignore minor search-crawler breadcrumb artifacts.\n"
                    "Set groundedVerdict to:\n"
                    "- 'supported' if retrieved evidence confirms the core claim\n"
                    "- 'refuted' if retrieved evidence directly contradicts the core claim\n"
                    "- 'unverifiable' if evidence is absent, ambiguous, or does not cover key parts of the claim\n"
                    "Also set frontend verdict ('true', 'false', 'misleading', or 'unverified'), "
                    "credibilityScore (0-100), a concise 2-3 sentence reason citing the retrieved context, "
                    "sources (include the exact source URLs from the retrieved evidence), and flags."
                ),
            },
            {
                "role": "user",
                "content": (
                    f'Claim to verify: "{claim}"\n\n'
                    f"{evidence_header}\n{evidence_block}\n\n"
                    "Return structured JSON with groundedVerdict, verdict, credibilityScore, reason, sources, and flags."
                ),
            },
        ],
        response_format=FAKENEWS_RESPONSE_FORMAT,
        max_completion_tokens=1024,
    )

    if data is None:
        return {
            "verdict": "unverified",
            "groundedVerdict": "unverifiable",
            "credibilityScore": 50,
            "reason": (
                "Retrieved web context for reference, but automated verification is currently unavailable."
                if evidence_urls
                else "No fact checks or external context found to verify this claim."
            ),
            "sources": evidence_urls,
            "flags": ["LLM verification unavailable"] if evidence_urls else ["No external sources found"],
            "factChecks": fact_checks,
        }

    data = _normalize_verdicts(data)
    credibility_score = max(0, min(100, round(float(data.get("credibilityScore", 50)))))

    raw_sources = [str(s).strip() for s in (data.get("sources") or []) if str(s).strip()]
    merged_sources: List[str] = []
    for src in raw_sources + evidence_urls:
        if src.startswith(("http://", "https://")) and src not in merged_sources:
            merged_sources.append(src)
    if not merged_sources:
        merged_sources = raw_sources

    return {
        "verdict": data["verdict"],
        "groundedVerdict": data["groundedVerdict"],
        "credibilityScore": credibility_score,
        "reason": str(data.get("reason") or ""),
        "sources": merged_sources,
        "flags": [str(f) for f in (data.get("flags") or [])],
        "factChecks": fact_checks,
        **({"model": model_used} if model_used else {}),
    }
