"""अपने Gmail inbox की पिछले 24 घंटे की mails पढ़ता है (पढ़ी/अनपढ़ी स्थिति नहीं बदलता)।"""
import email, imaplib
from datetime import datetime, timedelta, timezone
from email import policy
from email.utils import parsedate_to_datetime


def to_post(raw, now=None):
    m = email.message_from_bytes(raw, policy=policy.default)
    now = now or datetime.now(timezone.utc)
    hours = max(0, int((now - parsedate_to_datetime(m["Date"])).total_seconds() // 3600))
    part = m.get_body(preferencelist=("plain", "html"))
    text = part.get_content() if part else ""
    text = "\n".join(l for l in text.splitlines() if l.strip() != "---")
    if hours >= 24:
        return None
    return f"Posted: {hours}h\n{m['Subject']}\nFrom: {m['From']}\n{text}"


def fetch(user, password):
    since = (datetime.now() - timedelta(days=1)).strftime("%d-%b-%Y")
    posts = []
    with imaplib.IMAP4_SSL("imap.gmail.com") as box:
        box.login(user, password)
        box.select("INBOX", readonly=True)
        ids = box.search(None, "SINCE", since, "TEXT", "java")[1][0].split()
        for i in ids[-200:]:
            post = to_post(box.fetch(i, "(BODY.PEEK[])")[1][0][1])
            if post:
                posts.append(post)
    return "\n---\n".join(posts)
