"""Gmail tool: read-only access to the newsletter emails."""

import email
import email.policy
import imaplib
import os
import time
from email.utils import parseaddr

from agent.config import SENDERS


def wanted(platform: str, sender: str) -> bool:
    name, addr = parseaddr(sender)
    addr = addr.lower()
    if platform == "substack":  # skip Substack's own account and promo mail
        return addr.endswith("@substack.com") and not addr.startswith(("no-reply@", "on+", "on@"))
    if platform == "medium":
        return addr == SENDERS[platform] and "digest" in name.lower()
    return addr == SENDERS[platform]


def connect_gmail() -> imaplib.IMAP4_SSL:
    for attempt in range(5):  # the network may still be coming up after the Mac wakes
        try:
            box = imaplib.IMAP4_SSL("imap.gmail.com", timeout=30)
            break
        except OSError:
            if attempt == 4:
                raise
            time.sleep(20)
    box.login(os.environ["GMAIL_ADDRESS"], os.environ["GMAIL_APP_PASSWORD"].replace(" ", ""))
    return box


def read_mail(state: dict) -> tuple[list, dict]:
    """New newsletter emails, plus the mailbox position to save once the paper is written."""
    box = connect_gmail()
    try:
        box.select("INBOX", readonly=True)
        validity = box.response("UIDVALIDITY")[1][0].decode()
        last = state.get("last_uid", 0) if state.get("uidvalidity") == validity else 0
        mails, top = [], last
        for platform, sender in SENDERS.items():
            query = ["UID", f"{last + 1}:*"] if last else ["X-GM-RAW", '"newer_than:1d"']
            uids = box.uid("search", None, "FROM", f'"{sender}"', *query)[1][0].split()
            for uid in reversed(uids):  # newest first, so the per-platform cap drops old stories
                if int(uid) <= last:  # "N:*" always returns the newest mail, even an old one
                    continue
                raw = box.uid("fetch", uid, "(BODY.PEEK[])")[1][0][1]
                msg = email.message_from_bytes(raw, policy=email.policy.default)
                top = max(top, int(uid))
                if wanted(platform, str(msg["From"])):
                    mails.append((platform, msg))
        return mails, {"uidvalidity": validity, "last_uid": top}
    finally:
        box.logout()
