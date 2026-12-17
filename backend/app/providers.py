import json
from urllib.parse import urlsplit, urlunsplit

import httpx


class ProviderError(Exception):
    pass


def safe_url(value):
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            return None
        return urlunsplit(
            (parsed.scheme, parsed.netloc, parsed.path, parsed.query, "")
        )
    except (ValueError, TypeError, AttributeError):
        return None


class Providers:
    def __init__(self, settings):
        self.settings = settings

    async def search(self, query):
        async with httpx.AsyncClient(
            timeout=25,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            try:
                response = await client.get(
                    self.settings.search.rstrip("/") + "/search",
                    params={"q": query, "format": "json", "language": "en"},
                )
                response.raise_for_status()
                data = response.json()
            except (httpx.HTTPError, ValueError) as e:
                raise ProviderError(
                    "Search unavailable. Check SearXNG and JSON format configuration."
                ) from e

        results = []
        for item in data.get("results", [])[:10]:
            url = safe_url(item.get("url", ""))
            snippet = str(item.get("content") or "").strip()[:1200]
            if url and snippet:
                results.append(
                    {
                        "url": url,
                        "title": str(item.get("title") or url)[:250],
                        "snippet": snippet,
                        "query": query,
                    }
                )
        return results

    async def llm(self, system, payload):
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(180, connect=10),
            trust_env=False,
        ) as client:
            try:
                response = await client.post(
                    self.settings.ollama.rstrip("/") + "/api/chat",
                    json={
                        "model": self.settings.model,
                        "stream": False,
                        "format": "json",
                        "options": {
                            "temperature": 0.2,
                            "num_predict": 1800,
                            "num_ctx": 8192,
                        },
                        "messages": [
                            {"role": "system", "content": system},
                            {
                                "role": "user",
                                "content": json.dumps(payload, ensure_ascii=False),
                            },
                        ],
                    },
                )
                response.raise_for_status()
                data = json.loads(response.json()["message"]["content"])
                if not isinstance(data, dict):
                    raise ValueError("not an object")
                return data
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
                raise ProviderError(
                    "Ollama unavailable or returned invalid JSON. Check model and server."
                ) from e


class DemoProviders:
    """Synthetic fixtures, intentionally never represented as live evidence."""

    async def search(self, query):
        return [
            {
                "url": f"https://example.org/demo/{i}",
                "title": f"Synthetic source {i}",
                "snippet": (
                    f"Illustrative fixture {i} for {query}. "
                    "This is not real research evidence."
                ),
                "query": query,
            }
            for i in range(1, 4)
        ]

    async def llm(self, system, payload):
        if "PLANNER" in system:
            return {
                "queries": [
                    payload["topic"],
                    payload["topic"] + " limitations",
                    payload["topic"] + " evidence",
                ]
            }
        if "ANALYST" in system:
            return {
                "findings": [
                    {
                        "text": (
                            "This is a synthetic demonstration finding, "
                            "not a factual claim."
                        ),
                        "source_ids": ["S1", "S2"],
                    }
                ],
                "gaps": ["Live sources are disabled in demo mode."],
            }
        return {
            "summary": "Synthetic demo report. No real research was performed.",
            "sections": [
                {
                    "title": "Demonstration",
                    "text": (
                        "The pipeline collected fixture snippets and linked them "
                        "to a sample finding."
                    ),
                    "source_ids": ["S1", "S2"],
                }
            ],
            "limitations": ["Demo mode uses synthetic fixtures."],
        }
