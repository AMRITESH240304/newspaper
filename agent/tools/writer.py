"""Writer tool: build the Markdown newspaper and save files."""

import html
import re
from datetime import date
from pathlib import Path

from agent.config import OUT_DIR, PLATFORM_NAMES
from agent.models import Article
from agent.tools.links import squash


def safe(text: str) -> str:
    """Untrusted text as inert Markdown: no links, images, HTML or code fences."""
    text = re.sub(r"https?://\S+", "", squash(text))
    return html.escape(re.sub(r"([\\`*_\[\]#|~])", r"\\\1", text), quote=False)


def link(a: Article) -> str:
    return f"[{safe(a.title)}](<{a.url}>)"


def story(a: Article, also: dict) -> str:
    lines = [f"### {link(a)}", ""]
    if a.summary:
        lines += [safe(a.summary.summary), ""] + [f"- {safe(p)}" for p in a.summary.key_points]
    elif a.snippet:
        lines += [safe(a.snippet)]
    note = {"email_only": "From the email teaser only", "preview": "From a paid post's preview"}
    extra = [note[a.level]] if a.level in note else []
    extra += [f"Also on {PLATFORM_NAMES[d.platform]}: {link(d)}" for d in also.get(a.id, [])]
    if extra:
        lines += ["", "*" + " · ".join(extra) + "*"]
    return "\n".join(lines).rstrip() + "\n"


def render(stories: list[Article], also: dict, more: list[Article]) -> str:
    jobs = [a for a in stories if a.summary and a.summary.category == "opportunity"]
    news = [a for a in stories if a not in jobs]
    out = ["# The Daily Newspaper", f"**{date.today():%A, %d %B %Y}** · {len(stories)} stories\n"]
    if news:
        out += ["## Lead story\n", story(news[0], also)]
    if news[1:]:
        out += ["## Top headlines\n"]
        out += [f"{n}. {link(a)} ({PLATFORM_NAMES[a.platform]})" for n, a in enumerate(news[1:6], 1)]
        out += [""]
    for platform, name in PLATFORM_NAMES.items():
        if section := [a for a in news[1:] if a.platform == platform]:
            out += [f"## {name}\n"] + [story(a, also) for a in section]
    if jobs:
        out += ["## Opportunities\n"] + [story(a, also) for a in jobs]
    if more:
        out += ["## More links\n"] + [f"- {link(a)} ({PLATFORM_NAMES[a.platform]})" for a in more]
    return "\n".join(out).rstrip() + "\n"


def write_atomic(path: Path, text: str) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def new_paper_path() -> Path:
    OUT_DIR.mkdir(exist_ok=True)
    path, n = OUT_DIR / f"newspaper-{date.today()}.md", 1
    while path.exists():
        n += 1
        path = OUT_DIR / f"newspaper-{date.today()}-{n}.md"
    return path
