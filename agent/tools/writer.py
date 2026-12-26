"""Writer tool: build the edition the website shows, and save local files."""

import re
from datetime import date
from pathlib import Path

from agent.models import Article, Edition, Figure, Link, Story
from agent.tools.links import squash


def plain(text: str) -> str:
    """One line of text without URLs. The website escapes it, so no HTML can get through."""
    return squash(re.sub(r"https?://\S+", "", text))


def link(a: Article) -> Link:
    return Link(platform=a.platform, title=plain(a.title), url=a.url)


def story(a: Article, also: list[Article]) -> Story:
    s = a.summary
    return Story(
        **link(a).model_dump(),
        id=a.id,
        image=a.image,
        summary=plain(s.summary if s else a.snippet),
        key_points=[plain(p) for p in s.key_points] if s else [],
        category=s.category if s else "news",
        topic=s.topic if s else None,
        level=a.level if s else "email_only",
        also=[link(d) for d in also],
    )


def build_edition(
    stories: list[Article], also: dict, figures: list[Figure], more: list[Article]
) -> Edition:
    return Edition(
        date=str(date.today()),
        stories=[story(a, also.get(a.id, [])) for a in stories],
        figures=figures,
        more=[link(a) for a in more],
    )


def merge(old: Edition, new: Edition) -> Edition:
    """Add a later run to the same day's edition, keeping its lead story."""
    ids = {s.id for s in old.stories}
    urls = {m.url for m in old.more}
    return Edition(
        date=old.date,
        stories=old.stories + [s for s in new.stories if s.id not in ids],
        figures=(old.figures + [f for f in new.figures if f not in old.figures])[:4],
        more=old.more + [m for m in new.more if m.url not in urls],
    )


def write_atomic(path: Path, text: str) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)
