"""Orchestrator: runs every step in order. Plain code, no model."""

import json
import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import redis
from dotenv import load_dotenv

from agent import agents
from agent.agents import apply_layout, ask, check_figures, run_platform
from agent.config import EDITION_KEY, EDITION_TTL, KEY, MAX_ARTICLES, PLATFORM_NAMES, ROOT, STATE_KEY
from agent.models import Article, Edition, Layout
from agent.prompts import EDITOR_TASK
from agent.tools.gmail import read_mail
from agent.tools.links import extract_articles
from agent.tools.writer import build_edition, merge

log = logging.getLogger("newspaper")


def run(store, dry: bool = False) -> None:
    """A dry run reads mail and articles but calls no model and saves nothing."""
    state = json.loads(store.get(STATE_KEY) or "{}")
    seen = state.get("seen_urls", {})
    mails, position = read_mail(state)
    articles = extract_articles(mails, seen)
    log.info("%d mails, %d new articles", len(mails), len(articles))

    groups = {p: [a for a in articles if a.platform == p] for p in PLATFORM_NAMES}
    more = [a for g in groups.values() for a in g[MAX_ARTICLES:]]
    groups = {p: g[:MAX_ARTICLES] for p, g in groups.items() if g}
    chosen = [a for g in groups.values() for a in g]

    if not dry:  # reuse summaries left by a crashed run
        for a in chosen:
            if saved := store.get(KEY + a.id):
                old = Article.model_validate_json(saved)
                a.summary, a.level, a.image = old.summary, old.level, old.image

    if chosen:
        with ThreadPoolExecutor(len(PLATFORM_NAMES)) as pool:
            jobs = {p: pool.submit(run_platform, p, g, None if dry else store) for p, g in groups.items()}
        for p, job in jobs.items():
            if e := job.exception():
                log.error("%s agent failed (%s: %.200s)", p, type(e).__name__, e)

    if dry:
        for a in chosen:
            print(f"{a.platform:9}{a.level:11}{len(a.content):7} chars  {a.title[:70]}\n{'':9}{a.url}")
        print(f"{len(more)} more links")
        return

    if chosen:
        done = [a for a in chosen if a.summary]
        if not done:
            raise RuntimeError("every summary failed; mail will be retried on the next run")
        layout = None
        try:
            data = [{"id": a.id, "source": a.platform, "title": a.title, "summary": a.summary.summary}
                    for a in done]
            layout = ask(EDITOR_TASK, data, Layout)
        except Exception as e:
            log.error("editor failed, using email order (%s)", type(e).__name__)
        stories, also = apply_layout(done + [a for a in chosen if not a.summary], layout)
        edition = build_edition(stories, also, check_figures(layout, stories), more)
        key = EDITION_KEY + edition.date
        if saved := store.get(key):  # a second run on the same day adds to that day's edition
            edition = merge(Edition.model_validate_json(saved), edition)
        store.set(key, edition.model_dump_json(), ex=EDITION_TTL)
        log.info("saved %s with %d stories using %d Nemotron calls",
                 key, len(edition.stories), agents.calls_used())
    else:
        log.info("nothing new today")

    cutoff = str(date.today() - timedelta(days=30))
    seen = {u: d for u, d in seen.items() if d >= cutoff} | {a.url: str(date.today()) for a in articles}
    store.set(STATE_KEY, json.dumps(position | {"seen_urls": seen}))
    if chosen:
        store.delete(*[KEY + a.id for a in chosen])


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its logs would include tracking URLs
    load_dotenv(ROOT / ".env")
    store = redis.from_url(os.environ["REDIS_URI"], socket_timeout=15, socket_connect_timeout=15)
    if "--dry-run" in sys.argv:
        return run(store, dry=True)
    if "--scheduled" in sys.argv and store.exists(EDITION_KEY + str(date.today())):
        return log.info("today's edition is already published")
    lock = store.lock("newspaper:lock", timeout=1800, blocking=False)
    if not lock.acquire():
        sys.exit("another run is in progress")
    try:
        run(store)
    finally:
        lock.release()
