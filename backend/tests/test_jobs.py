import asyncio
from datetime import UTC, datetime, timedelta
from threading import Event

import httpx
from conftest import client_for
from sqlalchemy import select
from test_ingestion import FIXTURE, NOW, public_dns, spec


def test_dhaka_editions_use_only_due_windows(client, articles):
    from app.editions import build_editions

    db = client.app.state.db
    with db.session.begin() as session:
        build_editions(session, datetime(2026, 8, 2, 5, 59, tzinfo=UTC) - timedelta(hours=6))
        build_editions(session, datetime(2026, 8, 2, 11, 59, tzinfo=UTC))
    rows = client.get("/api/v1/editions?limit=10").json()["items"]
    morning = next(
        r for r in rows if r["edition_type"] == "morning" and r["edition_date"] == "2026-08-02"
    )
    assert [r["id"] for r in morning["articles"]] == [articles[2]]
    assert not any(
        r["edition_type"] == "evening" and r["edition_date"] == "2026-08-02" for r in rows
    )
    with db.session.begin() as session:
        build_editions(session, datetime(2026, 8, 2, 12, tzinfo=UTC))
        build_editions(session, datetime(2026, 8, 2, 12, tzinfo=UTC))
    rows = client.get("/api/v1/editions?edition_type=evening").json()["items"]
    assert len([r for r in rows if r["edition_date"] == "2026-08-02"]) == 1
    assert {r["id"] for r in rows[0]["articles"]} == {articles[0], articles[1]}


def test_one_source_failure_does_not_stop_refresh_and_run_is_persisted(local_app):
    from app.jobs import RefreshService
    from app.providers.news.registry import sync_registry
    from app.providers.news.rss import FeedError, parse_feed
    from app.providers.news.transport import Result

    class FixtureAdapter:
        async def fetch(self, client, target, etag, modified):
            await asyncio.sleep(0.01)
            if target.slug == "failed-test":
                raise FeedError("Fixture publisher refused request")
            return Result(FIXTURE.read_bytes(), '"fixture"', None)

        def parse(self, data, target, at):
            return parse_feed(data, target, at)

    with client_for(local_app) as client:
        db = local_app.state.db
        registry = {slug: spec(slug) for slug in ("publisher", "failed-test")}
        sync_registry(db, registry)

        async def run():
            service = RefreshService(db, registry, adapter=FixtureAdapter(), clock=lambda: NOW)
            local_app.state.refresh = service
            assert service.enqueue("manual") is True
            assert service.enqueue("manual") is False
            await service.task
            await service.stop()

        asyncio.run(run())
        status = client.get("/api/v1/system/status").json()
        assert status["last_refresh"]["added"] == 1
        assert status["last_refresh"]["failed"] == 1
        assert status["article_count"] == 1
        assert status["recent_errors"][0]["source_slug"] == "failed-test"
    with client_for(local_app) as client:
        assert client.get("/api/v1/system/status").json()["last_refresh"]["added"] == 1


def test_retention_preserves_stories_saved_in_local_profile(client, articles):
    from app.jobs import maintain
    from app.models import Article

    db = client.app.state.db
    assert client.post("/api/v1/bookmarks", json={"article_id": articles[0]}).is_success
    with db.session.begin() as session:
        maintain(session, db.settings, datetime(2026, 11, 29))
    with db.session() as session:
        assert list(session.scalars(select(Article.id))) == [articles[0]]


def test_stop_cancels_blocked_body_and_closes_publisher_transport(client, monkeypatch):
    from app import jobs
    from app.models import NewsSource, RefreshState
    from app.providers.news.registry import sync_registry
    from app.providers.news.transport import fetch_feed

    db = client.app.state.db
    registry = {"publisher": spec()}
    sync_registry(db, registry)

    async def run():
        entered = asyncio.Event()
        released = asyncio.Event()
        requests = []
        closed = []

        class SlowBody(httpx.AsyncByteStream):
            async def __aiter__(self):
                entered.set()
                await released.wait()
                yield FIXTURE.read_bytes()

            async def aclose(self):
                closed.append("response")

        class Transport(httpx.MockTransport):
            async def aclose(self):
                closed.append("transport")

        def reply(request):
            requests.append(request)
            return httpx.Response(200, stream=SlowBody())

        class FixtureAdapter(jobs.RSSAdapter):
            async def fetch(self, client, target, etag, modified):
                return await fetch_feed(client, target, etag=etag, modified=modified, resolver=public_dns)

        monkeypatch.setattr(jobs, "network_client", lambda: httpx.AsyncClient(transport=Transport(reply)))
        service = jobs.RefreshService(db, registry, adapter=FixtureAdapter(), clock=lambda: NOW)
        before = asyncio.all_tasks()
        assert service.enqueue("manual")
        await asyncio.wait_for(entered.wait(), timeout=2)
        stopping = asyncio.create_task(service.stop())
        try:
            done, _ = await asyncio.wait({stopping}, timeout=1)
            assert stopping in done, "shutdown waited for the publisher response"
            await stopping
            assert not service.running
            assert not service.enqueue("late")
            assert asyncio.all_tasks() == before
            assert closed == ["response", "transport"]
            assert len(requests) == 1
            with db.session() as session:
                source = session.scalar(select(NewsSource).filter_by(slug="publisher"))
                assert source.last_fetched_at is None and source.last_error is None
                state = session.get(RefreshState, 1)
                assert state.finished_at == NOW
                assert state.result["cancelled"] == 1
                assert state.result["failed"] == 0
        finally:
            released.set()
            await stopping

    asyncio.run(run())


def test_stop_does_not_retry_a_transient_publisher_failure(client):
    from app.jobs import RefreshService
    from app.providers.news.registry import sync_registry
    from app.providers.news.rss import FeedError

    db = client.app.state.db
    registry = {"publisher": spec()}
    sync_registry(db, registry)

    async def run():
        attempts = 0
        first_attempt = asyncio.Event()

        class RetryableAdapter:
            async def fetch(self, client, target, etag, modified):
                nonlocal attempts
                attempts += 1
                first_attempt.set()
                raise FeedError("Transient fixture failure", retryable=True)

        service = RefreshService(db, registry, adapter=RetryableAdapter(), clock=lambda: NOW)
        assert service.enqueue("manual")
        await asyncio.wait_for(first_attempt.wait(), timeout=2)
        await service.stop()
        assert attempts == 1

    asyncio.run(run())


def test_stop_drains_an_in_progress_persistence_transaction(client, monkeypatch):
    from app.jobs import RefreshService
    from app.models import Article, RefreshState
    from app.providers.news.registry import sync_registry
    from app.providers.news.rss import parse_feed
    from app.providers.news.transport import Result

    db = client.app.state.db
    registry = {"publisher": spec()}
    sync_registry(db, registry)

    class FixtureAdapter:
        async def fetch(self, client, target, etag, modified):
            return Result(FIXTURE.read_bytes(), None, None)

        parse = staticmethod(parse_feed)

    async def run():
        service = RefreshService(db, registry, adapter=FixtureAdapter(), clock=lambda: NOW)
        loop = asyncio.get_running_loop()
        entered = asyncio.Event()
        released = Event()
        persist = service.persist

        def held_persist(*args):
            loop.call_soon_threadsafe(entered.set)
            assert released.wait(3)
            return persist(*args)

        monkeypatch.setattr(service, "persist", held_persist)
        assert service.enqueue("manual")
        await asyncio.wait_for(entered.wait(), timeout=2)
        stopping = asyncio.create_task(service.stop())
        try:
            await asyncio.sleep(0)
            assert not stopping.done()
            assert not service.enqueue("manual")
        finally:
            released.set()
            await stopping
        assert not service.enqueue("late")
        with db.session() as session:
            assert session.scalar(select(Article.id)) is not None
            assert session.get(RefreshState, 1).result["added"] == 1

    asyncio.run(run())


def test_scheduler_uses_dhaka_and_installs_exactly_three_jobs(tmp_path):
    from app.config import Settings
    from app.database import Database
    from app.jobs import RefreshService
    from app.models import NewsSource

    async def run():
        db = Database(Settings(data_dir=tmp_path, startup_refresh=False))
        db.initialize()
        service = RefreshService(db, {})
        service.start()
        try:
            jobs = {item.id: item for item in service.scheduler.get_jobs()}
            assert set(jobs) == {"interval", "morning", "evening"}
            assert str(jobs["morning"].trigger.timezone) == "Asia/Dhaka"
            assert all(job.coalesce and job.max_instances == 1 for job in jobs.values())
            with db.session() as session:
                assert not list(session.scalars(select(NewsSource)))
        finally:
            await service.stop()
            db.engine.dispose()
        assert not service.scheduler.running

    asyncio.run(run())
