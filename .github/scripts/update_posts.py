"""Rewrites the latest-posts block in README.md from the blog RSS feed."""
import sys
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

FEED = "https://blogs.shrikrishnan.me/rss.xml"
ALLOWED_PREFIX = "https://blogs.shrikrishnan.me/"
README = "README.md"
LIMIT = 5
START, END = "<!-- POSTS:START -->", "<!-- POSTS:END -->"


def fetch_all():
    req = urllib.request.Request(FEED, headers={"User-Agent": "profile-readme-updater"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        root = ET.fromstring(resp.read())
    posts = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = item.findtext("pubDate")
        if not title or not link.startswith(ALLOWED_PREFIX):
            continue
        when = parsedate_to_datetime(pub) if pub else None
        posts.append((when, title, link))
    posts.sort(key=lambda p: p[0].timestamp() if p[0] else 0, reverse=True)
    return posts


def fetch_posts():
    return fetch_all()[:LIMIT]


def md_escape(text):
    return "".join("\\" + c if c in "[]()<>*_`|" else c for c in text)


def render(posts):
    if not posts:
        return "_Nothing published yet._"
    lines = []
    for when, title, link in posts:
        date = f" · {when.strftime('%d %b %Y')}" if when else ""
        lines.append(f"- [{md_escape(title)}]({link}){date}")
    return "\n".join(lines)


def main():
    text = open(README, encoding="utf-8").read()
    start, end = text.find(START), text.find(END)
    if start == -1 or end == -1 or end < start:
        sys.exit("POSTS markers not found in README.md")
    block = f"{START}\n{render(fetch_posts())}\n{END}"
    updated = text[:start] + block + text[end + len(END):]
    if updated != text:
        open(README, "w", encoding="utf-8", newline="\n").write(updated)
        print("README.md updated")
    else:
        print("No change")


if __name__ == "__main__":
    main()
