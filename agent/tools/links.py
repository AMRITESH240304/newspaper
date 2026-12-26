"""Link tool: turn newsletter emails into articles with clean, safe URLs."""

import hashlib
import logging
import os
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup

from agent.config import ARTICLE_URL, REDIRECT_HOSTS, UNSAFE_LINK
from agent.models import Article

log = logging.getLogger("newspaper")


def clean_url(url: str) -> str:
    """Drop the query and fragment: they carry tracking ids, tokens and the reader's email."""
    p = urlsplit(url)
    return f"https://{p.netloc.lower()}{p.path.rstrip('/')}"


def article_url(platform: str, url: str) -> str | None:
    url = clean_url(url)
    return url if ARTICLE_URL[platform].fullmatch(url) else None


def resolve(platform: str, url: str) -> str | None:
    """Follow redirects on the platform's own hosts until an article URL appears."""
    host = REDIRECT_HOSTS.get(platform)
    with httpx.Client(timeout=15, headers={"User-Agent": "Mozilla/5.0"}) as client:
        for _ in range(5):
            if found := article_url(platform, url):
                return found
            p = urlsplit(url)
            name = p.hostname or ""
            if not host or p.scheme != "https" or not (name == host or name.endswith("." + host)):
                return None
            if re.search(r"unsubscribe|report_abuse", url, re.I):
                return None
            with client.stream("GET", url) as r:
                if "location" not in r.headers:
                    return None
                url = urljoin(url, r.headers["location"])
    return None


def squash(text: str) -> str:
    return " ".join(text.split())


def snippet_near(anchor, title: str) -> str:
    """Teaser text beside a headline, without straying into a neighbouring story."""
    node = anchor
    for _ in range(6):
        if node.parent is None:
            break
        node = node.parent
        others = {squash(a.get_text(" ")) for a in node.find_all("a")} - {title}
        if any(len(o.split()) >= 5 for o in others):
            break
        text = squash(node.get_text(" ")).replace(title, "", 1).replace("Read Story →", "").strip()
        if len(text) > 40:
            return text[:400]
    return ""


def image_in(node) -> str:
    """First real picture in an email, skipping icons and 1x1 tracking pixels."""
    for img in node.find_all("img", src=re.compile(r"^https://(miro\.medium\.com|substackcdn\.com)/")):
        width, height = (str(img.get(k, "")).removesuffix("px") for k in ("width", "height"))
        if width.isdigit() and height.isdigit() and int(width) >= 100 and int(height) >= 100:
            return img["src"]
    return ""


def candidates(platform: str, msg) -> list[tuple[str, str, str, str]]:
    """(title, raw url, snippet, image) for each likely article link in a digest email."""
    body = msg.get_body(("html",))
    if body is None:
        return []
    soup = BeautifulSoup(body.get_content(), "html.parser")
    images = {}
    if platform == "medium":  # the thumbnail sits in its own link to the same story
        for a in soup.find_all("a", href=True):
            if image := image_in(a):
                images.setdefault(article_url(platform, a["href"]), image)
    found = []
    for a in soup.find_all("a", href=True):
        text = squash(a.get_text(" "))
        if platform == "medium":
            if not (heading := a.find("h2")) or not article_url(platform, a["href"]):
                continue
            title = squash(heading.get_text(" "))
            teaser = a.find("h3")
            found.append((title, a["href"], squash(teaser.get_text(" ")) if teaser else "",
                          images.get(article_url(platform, a["href"]), "")))
        elif len(text.split()) >= 5 and not UNSAFE_LINK.search(a["href"]) and not re.match(
            r"(unsubscribe|adjust your|report this)", text, re.I
        ):
            found.append((text, a["href"], snippet_near(a, text), ""))
    return found


def extract_articles(mails: list, seen: dict) -> list[Article]:
    me = os.environ["GMAIL_ADDRESS"]
    articles, links, failed = {}, [], 0

    def add(platform, title, url, **extra):
        if url not in seen and url not in articles:
            aid = hashlib.sha1(url.encode()).hexdigest()[:8]
            articles[url] = Article(id=aid, platform=platform, title=title, url=url, **extra)

    for platform, msg in mails:
        if platform == "substack":  # the email already holds the post; the header has its URL
            url = article_url(platform, str(msg["List-Post"] or "").strip("<> "))
            body = msg.get_body(("html",))
            if not url or body is None:
                log.warning("substack: skipped a mail that is not a post")
                continue
            soup = BeautifulSoup(body.get_content(), "html.parser")
            text = soup.get_text("\n", strip=True).replace(me, "")
            paid = re.search(r"post is for paid subscribers|unlock the rest|free trial to keep", text, re.I)
            add(platform, squash(str(msg["Subject"])), url, content=text, image=image_in(soup),
                snippet=squash(text)[:400], level="preview" if paid else "full")
        else:
            links += [(platform, *c) for c in candidates(platform, msg)]

    def safe_resolve(link):
        try:
            return resolve(link[0], link[2])
        except httpx.HTTPError as e:
            return e

    with ThreadPoolExecutor(6) as pool:
        for (platform, title, _, snippet, image), url in zip(links, pool.map(safe_resolve, links)):
            if isinstance(url, Exception):
                failed += 1
            elif url:
                add(platform, title, url, snippet=snippet.replace(me, ""), image=image)
    if failed:
        log.warning("%d links could not be opened", failed)
        if not articles:
            raise RuntimeError("no link could be opened; will retry on the next run")
    return list(articles.values())
