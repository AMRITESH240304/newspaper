"""Fetch tools: get the article text from dev.to and TinyFish."""

import logging
import os
from urllib.parse import urlsplit

import httpx

from agent.models import Article

log = logging.getLogger("newspaper")


def fetch_devto(articles: list[Article]) -> None:
    with httpx.Client(timeout=20) as client:
        for a in articles:
            try:
                r = client.get("https://dev.to/api/articles" + urlsplit(a.url).path)
                r.raise_for_status()
                a.content, a.level = r.json()["body_markdown"], "full"
            except (httpx.HTTPError, KeyError, ValueError) as e:
                log.warning("devto: using email text for %s (%s)", a.id, type(e).__name__)


def fetch_tinyfish(articles: list[Article]) -> None:
    try:
        r = httpx.post(
            "https://api.fetch.tinyfish.ai",
            headers={"X-API-Key": os.environ["TINY_FISH_API_KEY"]},
            json={"urls": [a.url for a in articles], "format": "markdown", "per_url_timeout_ms": 45000},
            timeout=120,
        )
        r.raise_for_status()
        pages = {p["url"]: p.get("text") for p in r.json()["results"]}
    except (httpx.HTTPError, KeyError, ValueError) as e:
        log.warning("tinyfish: using email text (%s)", type(e).__name__)
        return
    for a in articles:
        if isinstance(text := pages.get(a.url), str) and len(text) > 200:
            a.content, a.level = text, "full"
        else:
            log.warning("tinyfish: using email text for %s", a.id)
