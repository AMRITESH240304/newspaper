"""Settings: limits, paths, senders and link rules."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
MAX_ARTICLES = 10  # per platform; the rest are listed under "More links"
MAX_LLM_CALLS = 8  # hard cap per run: 5 normal calls + 3 retries

REDIS_TTL = 48 * 3600
KEY = "newspaper:article:"
STATE_KEY = "newspaper:state"  # last email read and links covered; never expires
EDITION_KEY = "newspaper:edition:"  # + YYYY-MM-DD; read by the website
EDITION_TTL = 7 * 24 * 3600

PLATFORM_NAMES = {
    "medium": "Medium",
    "substack": "Substack",
    "devto": "DEV Community",
    "techgig": "TechGig",
}
SENDERS = {
    "medium": "noreply@medium.com",
    "substack": "@substack.com",
    "devto": "yo@dev.to",
    "techgig": "newsletter@techgig.com",
}

ARTICLE_URL = {
    "medium": re.compile(r"https://([\w-]+\.)*medium\.com/(.+/)?[^/]+-[0-9a-f]{8,12}"),
    "devto": re.compile(r"https://dev\.to/\w+/[\w-]+-[0-9a-z]+"),
    "techgig": re.compile(r"https://(www\.)?techgig\.com/.+/\d{6,}"),
    "substack": re.compile(r"https://[\w.-]+/p/[\w-]+"),
}
REDIRECT_HOSTS = {"devto": "dev.to", "techgig": "techgig.com"}
# Following one of these could unsubscribe or sign in the mailbox owner.
UNSAFE_LINK = re.compile(r"unsubscribe|settings|preferences|magic|sign.?in|log.?in|report", re.I)
