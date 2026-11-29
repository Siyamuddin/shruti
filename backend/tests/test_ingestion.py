import asyncio
from datetime import datetime
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

NOW = datetime(2026, 8, 2, 2)
FIXTURE = Path(__file__).resolve().parents[2] / "data" / "fixtures" / "feed.xml"


def spec(slug="publisher", policy="headlines_only"):
    from app.providers.news.registry import SourceSpec

    return SourceSpec.model_validate(
        {
            "slug": slug,
            "name_bn": "পরীক্ষা প্রকাশক",
            "name_en": "Fixture Publisher",
            "language": "bn",
            "website_url": "https://publisher.example/",
            "feed_url": "https://publisher.example/feed/",
            "allowed_feed_hosts": ["publisher.example"],
            "allowed_article_hosts": ["publisher.example"],
            "enabled": True,
            "content_policy": policy,
            "verification": {
                "status": "verified",
                "verified_at": "2026-08-02T01:00:00Z",
                "notes": "fixture only",
            },
        }
    )


def test_normalizes_bengali_url_category_and_policy():
    from app.providers.news.rss import parse_feed, plain_text

    assert plain_text("বড়\u200b  খবর<script>bad</script>", 100) == "বড় খবর"
    data = FIXTURE.read_bytes()
    entries = parse_feed(data, spec(), NOW)
    assert len(entries) == 2
    title = entries[0]
    assert title.title == "বাংলাদেশে পরীক্ষামূলক শিরোনাম"
    assert title.canonical_url == "https://publisher.example/story?a=1"
    assert title.published_at == datetime(2026, 8, 2, 1)
    assert title.category == "bangladesh"
    assert title.excerpt is None
    permitted = parse_feed(data, spec(policy="headlines_and_permitted_excerpts_only"), NOW)
    assert permitted[0].excerpt == "শুধুমাত্র পরীক্ষার জন্য লেখা ছোট অনুচ্ছেদ।"


@pytest.mark.parametrize("body", [b"<html></html>", b"<rss>", b"<!DOCTYPE rss><rss/>"])
def test_rejects_nonfeed_or_dangerous_xml(body):
    from app.providers.news.rss import FeedError, parse_feed

    with pytest.raises(FeedError):
        parse_feed(body, spec(), NOW)


def test_deduplication_keeps_cross_publisher_attribution(tmp_path):
    from app.config import Settings
    from app.database import Database
    from app.models import Article, NewsSource
    from app.providers.news.registry import sync_registry
    from app.providers.news.rss import parse_feed, save_articles

    db = Database(Settings(data_dir=tmp_path))
    db.initialize()
    registry = {slug: spec(slug) for slug in ("publisher", "another")}
    sync_registry(db, registry)
    with db.session.begin() as session:
        for source in session.scalars(select(NewsSource)):
            entries = parse_feed(FIXTURE.read_bytes(), registry[source.slug], NOW)
            assert save_articles(session, source.id, entries, NOW) == 1
            assert save_articles(session, source.id, entries, NOW) == 0
    with db.session() as session:
        assert len(list(session.scalars(select(Article)))) == 2
    db.engine.dispose()


def test_registry_enables_only_independently_audited_headline_feeds():
    from app.providers.news.registry import load_registry

    registry = load_registry()
    expected = {"prothom-alo", "bdnews24-bangla", "bangla-tribune", "jago-news-24", "ittefaq"}
    assert {slug for slug, entry in registry.items() if entry.enabled} == expected
    for slug in expected:
        entry = registry[slug]
        assert entry.verification.status == "verified"
        assert entry.content_policy == "headlines_only"


async def public_dns(host):
    assert host == "publisher.example"
    return ["93.184.216.34"]


def test_fetch_pins_ip_preserves_sni_and_sends_conditional_headers():
    from app.providers.news.transport import fetch_feed

    def reply(request):
        assert request.url.host == "93.184.216.34"
        assert request.headers["Host"] == "publisher.example"
        assert request.extensions["sni_hostname"] == "publisher.example"
        assert request.headers["If-None-Match"] == '"fresh"'
        return httpx.Response(304)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            result = await fetch_feed(client, spec(), etag='"fresh"', resolver=public_dns)
            assert result.body is None

    asyncio.run(run())


def test_publisher_client_does_not_store_response_cookies():
    from app.providers.news.transport import network_client

    async def run():
        async with network_client() as client:
            response = httpx.Response(
                200,
                request=httpx.Request("GET", "https://publisher.example/feed/"),
                headers={"Set-Cookie": "fixture_preference=off; Path=/"},
            )
            client.cookies.extract_cookies(response)
            assert not client.cookies

    asyncio.run(run())


def test_concurrent_publisher_fetches_omit_client_cookies_on_every_hop():
    from app.providers.news.transport import fetch_feed

    async def run():
        requests = []
        both_started = asyncio.Event()

        async def reply(request):
            requests.append(request)
            if request.url.path == "/feed/":
                if len(requests) == 2:
                    both_started.set()
                await both_started.wait()
                return httpx.Response(302, headers={"Location": "/latest/"})
            return httpx.Response(304)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(reply),
            headers={"Cookie": "fixture_preference=off"},
            cookies={"fixture_session": "unused"},
            follow_redirects=True,
        ) as client:
            async with asyncio.timeout(2):
                results = await asyncio.gather(
                    *(fetch_feed(client, spec(), etag=tag, resolver=public_dns) for tag in ('"a"', '"b"'))
                )
            assert all(result.body is None for result in results)
            assert sorted(
                (request.url.path, request.headers["If-None-Match"]) for request in requests
            ) == [("/feed/", '"a"'), ("/feed/", '"b"'), ("/latest/", '"a"'), ("/latest/", '"b"')]
            assert all("Cookie" not in request.headers for request in requests)

    asyncio.run(run())


@pytest.mark.parametrize("case", ["private_dns", "redirect", "oversize", "blocked", "gzip_bomb"])
def test_fetch_defensive_rejections(case):
    import gzip

    from app.providers.news.rss import FeedError
    from app.providers.news.transport import MAX_BYTES, fetch_feed

    async def private_dns(_):
        return ["127.0.0.1", "93.184.216.34"]

    def reply(request):
        if case == "private_dns":
            pytest.fail("Private destination reached the transport")
        if case == "redirect":
            return httpx.Response(302, headers={"location": "https://foreign.example/feed"})
        if case == "oversize":
            return httpx.Response(200, headers={"Content-Length": str(MAX_BYTES + 1)})
        if case == "gzip_bomb":
            return httpx.Response(
                200,
                headers={"Content-Encoding": "gzip"},
                stream=httpx.ByteStream(gzip.compress(b"a" * (MAX_BYTES + 1))),
            )
        return httpx.Response(403)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            with pytest.raises(FeedError):
                await fetch_feed(
                    client, spec(), resolver=private_dns if case == "private_dns" else public_dns
                )

    asyncio.run(run())
