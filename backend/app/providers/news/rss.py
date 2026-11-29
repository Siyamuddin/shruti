import re
from calendar import timegm
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from difflib import SequenceMatcher
from hashlib import sha256
from html.parser import HTMLParser
from urllib.parse import parse_qsl, unquote, urlencode, urljoin, urlsplit, urlunsplit
from xml.etree import ElementTree

import feedparser
from sqlalchemy import or_, select

from ...categories import category_for, normalize
from ...models import Article
from .registry import SourceSpec

MAX_BYTES = 2_000_000


class FeedError(Exception):
    def __init__(self, message, *, retryable=False, cooldown_seconds=0):
        super().__init__(message)
        self.retryable = retryable
        self.cooldown_seconds = cooldown_seconds


class TextOnly(HTMLParser):
    hidden = frozenset({"script", "style", "iframe", "object", "template", "svg"})
    blocks = frozenset({"p", "div", "br", "li", "hr", "section", "h1", "h2", "h3"})

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.stack: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.hidden:
            self.stack.append(tag)
        if not self.stack and tag in self.blocks:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.stack and tag == self.stack[-1]:
            self.stack.pop()
        if not self.stack and tag in self.blocks:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.stack:
            self.parts.append(data)


def plain_text(value, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    parser = TextOnly()
    parser.feed(value[: max(4096, limit * 8)])
    parser.close()
    return normalize("".join(parser.parts))[:limit].strip()


def safe_url(value: str, hosts: list[str], *, base: str = "", allow_http=False):
    if (
        not value
        or len(value) > 4096
        or "\\" in value
        or any(ord(c) <= 32 or ord(c) == 127 for c in value)
    ):
        return None
    try:
        url = urlsplit(urljoin(base, value))
        host = url.hostname
        expected = 80 if url.scheme == "http" else 443
        if (
            host not in hosts
            or url.scheme not in ({"http", "https"} if allow_http else {"https"})
            or url.port not in (None, expected)
            or url.username is not None
            or url.password is not None
        ):
            return None
        return url
    except ValueError:
        return None


def canonical_url(value: str, spec: SourceSpec) -> str | None:
    url = safe_url(value, spec.allowed_article_hosts, base=spec.website_url)
    if not url or url.path in ("", "/"):
        return None
    try:
        params = [
            (k, v)
            for k, v in parse_qsl(url.query, keep_blank_values=True, max_num_fields=100)
            if not (
                k.lower().startswith("utm_") or k.lower() in {"fbclid", "gclid", "mc_cid", "mc_eid"}
            )
        ]
    except ValueError:
        return None
    return urlunsplit(("https", url.hostname, url.path, urlencode(params), ""))


def timestamp(entry, now):
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        if when := entry.get(key):
            try:
                dt = datetime.fromtimestamp(timegm(when), UTC).replace(tzinfo=None)
            except (ValueError, OverflowError, OSError):
                continue
            if datetime(1995, 1, 1) <= dt <= now + timedelta(minutes=10):
                return dt
    return None


@dataclass(frozen=True)
class Entry:
    title: str
    canonical_url: str
    external_id: str | None
    excerpt: str | None
    author: str | None
    category: str
    published_at: datetime | None
    content_hash: str


def parse_feed(data: bytes, spec: SourceSpec, now: datetime) -> list[Entry]:
    if (
        len(data) > MAX_BYTES
        or b"\x00" in data
        or re.search(rb"<!\s*(DOCTYPE|ENTITY)", data, re.IGNORECASE)
    ):
        raise FeedError("Feed exceeds XML safety limits")
    try:
        root = ElementTree.fromstring(data)
    except (ElementTree.ParseError, ValueError, LookupError) as exc:
        raise FeedError("Malformed XML feed") from exc
    if root.tag not in {
        "rss",
        "{http://www.w3.org/2005/Atom}feed",
        "{http://purl.org/atom/ns#}feed",
        "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}RDF",
    }:
        raise FeedError("Response is not RSS or Atom")
    feed = feedparser.parse(data)
    if not feed.version or (feed.bozo and not feed.entries):
        raise FeedError("Malformed RSS or Atom feed")
    entries = []
    for raw in feed.entries[:300]:
        title = plain_text(raw.get("title"), 500)
        link = next(
            (
                link.get("href", "")
                for link in raw.get("links", [])
                if link.get("rel") == "alternate"
            ),
            raw.get("link", ""),
        )
        url = canonical_url(link, spec)
        if not url or not re.search(r"[অ-হৎড়-য়]", title):
            continue
        category = category_for(
            [tag.get("term") or "" for tag in raw.get("tags", [])], unquote(urlsplit(url).path)
        )
        # `content` is deliberately ignored. Only a documented policy enables RSS summary excerpts.
        excerpt = None
        if spec.content_policy == "headlines_and_permitted_excerpts_only":
            summary = plain_text(raw.get("summary"), 320)
            if summary and summary != title:
                excerpt = summary
        entries.append(
            Entry(
                title,
                url,
                plain_text(raw.get("id"), 512) or None,
                excerpt,
                (plain_text(raw.get("author"), 180) or None) if excerpt else None,
                category,
                timestamp(raw, now),
                sha256(title.casefold().encode()).hexdigest(),
            )
        )
    if feed.entries and not entries:
        raise FeedError("Feed contains no usable Bengali stories on allowed publisher domains")
    return entries


def is_duplicate(db, source_id, entry):
    base = Article.source_id == source_id
    identity = Article.canonical_url == entry.canonical_url
    if entry.external_id:
        identity = or_(identity, Article.external_id == entry.external_id)
    if db.scalar(select(Article.id).where(base, identity).limit(1)) is not None:
        return True
    if entry.published_at is None or len(entry.title) < 35:
        return False
    same_category = Article.category == entry.category
    same_window = Article.published_at.between(
        entry.published_at - timedelta(hours=1), entry.published_at + timedelta(hours=1)
    )
    if (
        db.scalar(
            select(Article.id)
            .where(base, same_category, same_window, Article.content_hash == entry.content_hash)
            .limit(1)
        )
        is not None
    ):
        return True
    if len(entry.title) < 80:
        return False
    # Only collapse an almost-identical long title on the same source, category and hour.
    digits = re.findall(r"\d+", entry.title)
    recent = db.scalars(
        select(Article.title)
        .where(base, same_category, same_window)
        .order_by(Article.published_at.desc(), Article.id.desc())
        .limit(30)
    )
    return any(
        re.findall(r"\d+", title) == digits
        and SequenceMatcher(None, title, entry.title, autojunk=False).ratio() >= 0.985
        for title in recent
    )


def save_articles(db, source_id: int, entries: list[Entry], now: datetime) -> int:
    added = 0
    for entry in entries:
        if is_duplicate(db, source_id, entry):
            continue
        db.add(
            Article(
                source_id=source_id,
                external_id=entry.external_id,
                canonical_url=entry.canonical_url,
                title=entry.title,
                excerpt=entry.excerpt,
                author=entry.author,
                category=entry.category,
                published_at=entry.published_at,
                fetched_at=now,
                content_hash=entry.content_hash,
                content_permission="headline_excerpt" if entry.excerpt else "headline_only",
            )
        )
        added += 1
    db.flush()
    return added
