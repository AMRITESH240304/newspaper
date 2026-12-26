"""The four platform agents and the editor agent."""

import json
import logging
import os
import re
import threading
import time

from langchain_nvidia_ai_endpoints import ChatNVIDIA
from pydantic import BaseModel

from agent.config import KEY, MAX_LLM_CALLS, MODEL, PLATFORM_NAMES, REDIS_TTL
from agent.models import Article, Batch, Figure, Item, Layout
from agent.prompts import FOCUS, GUARDRAILS, SUMMARY_TASK
from agent.tools.fetch import fetch_devto, fetch_tinyfish

log = logging.getLogger("newspaper")

# Medium and Substack are missing on purpose: their text comes from the email.
FETCHERS = {"devto": fetch_devto, "techgig": fetch_tinyfish}

_calls = 0
_calls_lock = threading.Lock()


def calls_used() -> int:
    return _calls


def ask(system: str, data: list[dict], schema: type[BaseModel]):
    """One Nemotron call with a validated JSON reply; one retry, within the per-run cap."""
    global _calls
    # Not with_structured_output: it silently makes up to 3 calls when a reply does not parse.
    llm = ChatNVIDIA(
        model=MODEL, api_key=os.environ["NVIDIA_API_KEY"], temperature=0.2, max_completion_tokens=8000,
        usage_telemetry_enabled=False,
    ).bind(response_format={
        "type": "json_schema",
        "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema(), "strict": True},
    })
    messages = [("system", system + GUARDRAILS), ("human", json.dumps(data, ensure_ascii=False))]
    for attempt in range(2):
        with _calls_lock:
            if _calls >= MAX_LLM_CALLS:
                raise RuntimeError("Nemotron call limit for this run reached")
            _calls += 1
        try:
            # Streamed: the client's 60 s timeout then covers silence, not the whole reply.
            reply = "".join(str(chunk.content) for chunk in llm.stream(messages))
            return schema.model_validate_json(reply[reply.find("{") : reply.rfind("}") + 1])
        except Exception as e:  # the client raises bare Exception for HTTP errors
            log.warning("%s call failed (%s: %.200s)", schema.__name__, type(e).__name__, e)
            if attempt:
                raise
            time.sleep(15)


def grounded(text: str, source: str) -> bool:
    """False if the text contains a number that the source does not."""
    numbers = lambda s: set(re.findall(r"\d+(?:\.\d+)?", s.replace(",", "")))
    return numbers(text) <= numbers(source)


def check_summary(item: Item, source: str) -> Item | None:
    if not item.summary.strip() or not grounded(item.summary, source):
        return None
    points = [p[:300] for p in item.key_points if p.strip() and grounded(p, source)][:4]
    return item.model_copy(update={"summary": item.summary[:900], "key_points": points})


def run_platform(platform: str, articles: list[Article], store) -> None:
    """One platform agent: fetch its articles, summarize them in one call, save to Redis."""
    fetch = FETCHERS.get(platform)
    todo = [a for a in articles if a.summary is None]
    if not todo:
        return
    if fetch:
        fetch(todo)
    if store is None:
        return
    limit = min(12000, 40000 // len(todo))
    texts = {a.id: (a.content or a.snippet)[:limit] for a in todo}
    data = [{"id": a.id, "title": a.title, "text": texts[a.id]} for a in todo]
    items = {i.id: i for i in ask(SUMMARY_TASK.format(name=PLATFORM_NAMES[platform], focus=FOCUS[platform]), data, Batch).items}
    for a in todo:
        if a.id in items:
            a.summary = check_summary(items[a.id], f"{a.title} {texts[a.id]}")
            if a.summary and a.level == "email_only":  # bullets would only repeat the teaser
                a.summary.key_points = []
        if a.summary is None:
            log.warning("%s: no usable summary for %s", platform, a.id)
            continue
        store.set(KEY + a.id, a.model_dump_json(exclude={"content"}), ex=REDIS_TTL)


def apply_layout(articles: list[Article], layout: Layout | None) -> tuple[list[Article], dict]:
    """Turn the editor's ids into an order. Unknown ids are ignored, missing ones appended."""
    by_id = {a.id: a for a in articles}
    ranked = [i for i in layout.ranked_ids if i in by_id] if layout else []
    order = list(dict.fromkeys(ranked + list(by_id)))
    dupes = {}
    for d in layout.duplicates if layout else []:
        if d.duplicate_id in by_id and d.kept_id in by_id and d.duplicate_id != d.kept_id:
            if d.kept_id not in dupes and d.duplicate_id not in dupes.values():
                dupes[d.duplicate_id] = d.kept_id
    also = {}
    for dup, kept in dupes.items():
        also.setdefault(kept, []).append(by_id[dup])
    return [by_id[i] for i in order if i not in dupes], also


def check_figures(layout: Layout | None, stories: list[Article]) -> list[Figure]:
    """Keep up to 4 figures whose value really appears in the story they point to."""
    text = {a.id: f"{a.summary.summary} {' '.join(a.summary.key_points)}" for a in stories if a.summary}
    good = []
    for f in layout.figures if layout else []:
        source = text.get(f.story_id, "")
        if re.search(r"\d", f.value) and len(f.value) <= 16 and len(f.label) <= 40 and grounded(
            f"{f.value} {f.label}", source
        ):
            good.append(f)
    return good[:4]
