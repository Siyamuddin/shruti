import asyncio
import logging
from datetime import UTC, timedelta
from typing import Protocol

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import APIRouter, Request, Response
from sqlalchemy import delete, func, select, text

from .audio import sample_catalog, within
from .catalog import source_record, source_statement
from .clock import DHAKA
from .editions import build_editions
from .http_api import DB
from .models import (
    PROFILE,
    Article,
    AudioAsset,
    Bookmark,
    DailyEdition,
    ListeningProgress,
    ListeningQueue,
    NewsSource,
    RefreshState,
    UserPreferences,
    iso,
    utc_now,
)
from .providers.news.rss import FeedError, parse_feed, save_articles
from .providers.news.transport import Result, fetch_feed, network_client

router = APIRouter()
logger = logging.getLogger(__name__)
# Publisher-specific minimums observed by the local feed audit; manual also respects them.
MIN_POLL_SECONDS = {
    "prothom-alo": 3600,
    "bdnews24-bangla": 3600,
    "jago-news-24": 900,
    "bangla-tribune": 120,
    "ittefaq": 120,
}


class NewsAdapter(Protocol):
    async def fetch(self, client, spec, etag, modified) -> Result: ...
    def parse(self, data, spec, now): ...


class RSSAdapter:
    async def fetch(self, client, spec, etag, modified):
        return await fetch_feed(client, spec, etag=etag, modified=modified)

    def parse(self, data, spec, now):
        return parse_feed(data, spec, now)


def maintain(db, settings, now):
    deadline = now - timedelta(days=settings.retention_days)
    prefs = db.get(UserPreferences, PROFILE)
    root = settings.data_dir / "audio" / "articles"
    current_bytes = 0
    # Only application-managed article audio is evictable, never supplied demos.
    for asset in db.scalars(
        select(AudioAsset)
        .where(AudioAsset.is_demo.is_(False), AudioAsset.status == "ready")
        .order_by(AudioAsset.created_at.desc(), AudioAsset.id.desc())
    ):
        path = within(root, asset.audio_path) if asset.audio_path else None
        if path:
            size = path.stat().st_size
            if current_bytes + size <= prefs.audio_cache_limit_mb * 1_000_000:
                current_bytes += size
                continue
            path.unlink(missing_ok=True)
        asset.audio_path = None
        asset.status = "unavailable"
    keep = [
        ~select(model.article_id).where(model.article_id == Article.id).exists()
        for model in (Bookmark, ListeningQueue, ListeningProgress, AudioAsset)
    ]
    db.execute(
        delete(Article).where(
            func.coalesce(Article.published_at, Article.fetched_at) < deadline, *keep
        )
    )
    db.execute(delete(DailyEdition).where(DailyEdition.edition_date < deadline.date()))


class RefreshService:
    def __init__(self, db, registry, *, adapter: NewsAdapter | None = None, clock=utc_now):
        self.db = db
        self.settings = db.settings
        self.registry = registry
        self.adapter = adapter or RSSAdapter()
        self.clock = clock
        self.scheduler = AsyncIOScheduler(
            timezone=DHAKA,
            job_defaults={
                "coalesce": True,
                "max_instances": 1,
                "misfire_grace_time": None,
            },
        )
        self.task: asyncio.Task | None = None
        self._stopping = False
        self._network_tasks: set[asyncio.Task] = set()

    def automatic_enabled(self):
        with self.db.session() as db:
            return self.settings.scheduler_enabled and db.get(UserPreferences, PROFILE).auto_refresh

    @property
    def running(self):
        return self.task is not None and not self.task.done()

    def start(self):
        if not self._stopping and self.settings.scheduler_enabled and not self.scheduler.running:
            self.scheduler.add_job(
                self.periodic,
                "interval",
                minutes=self.settings.refresh_minutes,
                args=["interval"],
                id="interval",
                replace_existing=True,
            )
            for label, hour in (("morning", 6), ("evening", 18)):
                self.scheduler.add_job(
                    self.periodic,
                    "cron",
                    hour=hour,
                    minute=0,
                    args=[label],
                    id=label,
                    timezone=DHAKA,
                    replace_existing=True,
                )
            self.scheduler.start()
            if self.settings.startup_refresh and self.automatic_enabled():
                self.enqueue("startup")

    async def periodic(self, trigger):
        if self.automatic_enabled():
            self.enqueue(trigger)

    def enqueue(self, trigger):
        if self._stopping or self.running:
            return False
        self.task = asyncio.create_task(self.run(trigger), name="shruti-refresh")
        return True

    async def stop(self):
        if not self._stopping:
            self._stopping = True
            if self.scheduler.running:
                self.scheduler.pause()
                self.scheduler.shutdown(wait=False)
            for task in self._network_tasks:
                task.cancel()
        if self.scheduler.running:
            # APScheduler posts the shutdown callback to the event loop.
            await asyncio.sleep(0)
        # Join refresh workers and close the client before the lifespan disposes the DB.
        # Don't cancel the parent: cancelling to_thread would abandon running transactions.
        if self.task:
            await self.task

    def next_run(self):
        if not self.automatic_enabled() or not self.scheduler.running:
            return None
        times = [job.next_run_time for job in self.scheduler.get_jobs() if job.next_run_time]
        return iso(min(times).astimezone(UTC).replace(tzinfo=None)) if times else None

    def mark_start(self, start, trigger):
        with self.db.session.begin() as db:
            state = db.get(RefreshState, 1)
            if state is None:
                state = RefreshState(id=1)
                db.add(state)
            state.started_at, state.trigger = start, trigger
            active = []
            skipped = 0
            for source in db.scalars(select(NewsSource).where(NewsSource.enabled.is_(True))):
                spec = self.registry.get(source.slug)
                if (
                    not spec
                    or not spec.enabled
                    or spec.verification.status != "verified"
                    or source.feed_url != spec.feed_url
                ):
                    continue
                if source.next_poll_at and source.next_poll_at > start:
                    skipped += 1
                else:
                    active.append((source.id, spec, source.etag, source.last_modified))
            return active, skipped

    async def fetch_with_retries(self, client, spec, etag, modified):
        for delay in (0.3, 0.6):
            try:
                return await self.adapter.fetch(client, spec, etag, modified)
            except FeedError as exc:
                if not exc.retryable:
                    raise
                await asyncio.sleep(delay)
        return await self.adapter.fetch(client, spec, etag, modified)

    async def fetch_one(self, semaphore, client, target):
        source_id, spec, etag, modified = target
        async with semaphore:
            if self._stopping:
                return None
            try:
                task = asyncio.current_task()
                assert task is not None
                # Only a pending request or its retry sleep is safe to cancel. Parsing
                # and DB writes run in threads and must be joined by the parent.
                self._network_tasks.add(task)
                try:
                    result = await self.fetch_with_retries(client, spec, etag, modified)
                finally:
                    self._network_tasks.discard(task)
                at = self.clock()
                entries = (
                    await asyncio.to_thread(self.adapter.parse, result.body, spec, at)
                    if result.body is not None
                    else []
                )
                added = await asyncio.to_thread(
                    self.persist, source_id, spec.slug, at, result, entries, None
                )
                return added, result.body is None, False
            except FeedError as exc:
                error = exc
            except Exception:
                logger.exception("Source %s failed unexpectedly", spec.slug)
                error = FeedError("Unexpected feed processing failure")
            await asyncio.to_thread(
                self.persist, source_id, spec.slug, self.clock(), None, [], error
            )
            return 0, False, True

    def persist(self, source_id, slug, now, result, entries, error):
        with self.db.session.begin() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            row = db.get(NewsSource, source_id)
            row.last_fetched_at = now
            cooldown = MIN_POLL_SECONDS.get(slug, 0)
            if error:
                cooldown = max(cooldown, error.cooldown_seconds)
            row.next_poll_at = now + timedelta(seconds=cooldown) if cooldown else None
            if error:
                row.last_error, row.health_status = str(error), "error"
                return 0
            row.last_success_at, row.last_error, row.health_status = now, None, "healthy"
            row.etag, row.last_modified = result.etag, result.last_modified
            return save_articles(db, source_id, entries, now)

    def finish(self, now, result):
        with self.db.session.begin() as db:
            db.execute(text("BEGIN IMMEDIATE"))
            build_editions(db, now)
            maintain(db, self.settings, now)
            state = db.get(RefreshState, 1)
            state.finished_at, state.result = now, result

    async def run(self, trigger):
        start = self.clock()
        result = {"added": 0, "failed": 0, "unchanged": 0, "attempted": 0, "skipped": 0}
        try:
            active, result["skipped"] = await asyncio.to_thread(self.mark_start, start, trigger)
            result["attempted"] = len(active)
            async with network_client() as client:
                semaphore = asyncio.Semaphore(3)
                outcomes = await asyncio.gather(
                    *(self.fetch_one(semaphore, client, target) for target in active),
                    return_exceptions=True,
                )
            cancelled = 0
            for outcome in outcomes:
                if outcome is None or (self._stopping and isinstance(outcome, asyncio.CancelledError)):
                    cancelled += 1
                    continue
                if isinstance(outcome, BaseException):
                    logger.error("Unexpected refresh exception", exc_info=outcome)
                    result["failed"] += 1
                    continue
                added, unchanged, failed = outcome
                result["added"] += added
                result["unchanged"] += unchanged
                result["failed"] += failed
            summary = (
                {**result, "cancelled": cancelled, "error": "Refresh interrupted by shutdown"}
                if cancelled
                else result
            )
            await asyncio.to_thread(self.finish, self.clock(), summary)
        except Exception:
            logger.exception("Failed to complete Shruti refresh")
            try:
                with self.db.session.begin() as db:
                    state = db.get(RefreshState, 1)
                    if state is not None:
                        state.finished_at, state.result = (
                            self.clock(),
                            {**result, "error": "Refresh could not finish"},
                        )
            except Exception:
                logger.exception("Could not persist refresh failure")


def file_bytes(path):
    return path.stat().st_size if path.is_file() and not path.is_symlink() else 0


@router.get("/system/status")
def status(request: Request, db: DB):
    service = request.app.state.refresh
    config = service.settings
    state = db.get(RefreshState, 1)
    src = [
        source_record(source, count, request.app.state.registry.get(source.slug), detail=True)
        for source, count in db.execute(source_statement().order_by(NewsSource.id))
    ]
    errors = sorted(
        (source for source in src if source["last_error"]),
        key=lambda source: str(source["last_fetched_at"] or ""),
        reverse=True,
    )
    recent = [
        {
            "source_slug": source["slug"],
            "message": source["last_error"],
            "at": source["last_fetched_at"],
        }
        for source in errors[:10]
    ]
    last = state.result if state else None
    if last and last.get("error"):
        recent.insert(
            0, {"source_slug": None, "message": last["error"], "at": iso(state.finished_at)}
        )
    audio_dir = config.data_dir / "audio"
    samples = list(sample_catalog(audio_dir / "samples"))
    assets = list(
        db.scalars(
            select(AudioAsset).where(AudioAsset.status == "ready", AudioAsset.is_demo.is_(False))
        )
    )
    article_files = [
        path
        for asset in assets
        if asset.audio_path and (path := within(audio_dir / "articles", asset.audio_path))
    ]
    audio_bytes = sum(file_bytes(path) for path in article_files) + sum(
        file_bytes(audio_dir / "samples" / f"{sample['id']}.wav") for sample in samples
    )
    database_bytes = file_bytes(config.db_path) + file_bytes(
        config.db_path.with_suffix(".sqlite3-wal")
    )
    count = db.scalar(select(func.count(Article.id)))
    audio_count = len(samples) + len(article_files)
    automatic = service.automatic_enabled()
    last_at = iso(state.finished_at) if state else None
    next_at = service.next_run()
    return {
        "status": "ok",
        "backend": {"status": "ok"},
        "database": {"status": "ok", "healthy": True, "size_bytes": database_bytes},
        "scheduler": {
            "running": automatic,
            "status": "ok" if automatic else "disabled",
            "last_refresh_at": last_at,
            "next_refresh_at": next_at,
        },
        "counts": {"articles": count, "audio_available": audio_count},
        "storage": {
            "total_bytes": database_bytes + audio_bytes,
            "database_bytes": database_bytes,
            "audio_bytes": audio_bytes,
        },
        "scheduler_enabled": automatic,
        "refresh_running": service.running,
        "last_refresh_started_at": iso(state.started_at) if state else None,
        "last_refresh_at": last_at,
        "last_refresh": last,
        "last_refresh_trigger": state.trigger if state else None,
        "next_refresh_at": next_at,
        "timezone": "Asia/Dhaka",
        "article_count": count,
        "audio_count": audio_count,
        "storage_bytes": database_bytes + audio_bytes,
        "database_bytes": database_bytes,
        "audio_bytes": audio_bytes,
        "sources": src,
        "recent_errors": recent,
    }


@router.post("/system/refresh", status_code=202)
async def refresh(request: Request, response: Response):
    accepted = request.app.state.refresh.enqueue("manual")
    if not accepted:
        response.status_code = 200
    return {
        "status": "accepted" if accepted else "running",
        "accepted": accepted,
        "refresh_running": True,
    }
