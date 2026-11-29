from datetime import UTC, date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

PROFILE = 1


def utc_now() -> datetime:
    # SQLite stores UTC as a timezone-naive DATETIME; always convert at the boundaries.
    return datetime.now(UTC).replace(tzinfo=None)


def iso(value: datetime | None) -> str | None:
    return value.replace(tzinfo=UTC).isoformat().replace("+00:00", "Z") if value else None


class Base(DeclarativeBase):
    pass


class NewsSource(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name_bn: Mapped[str] = mapped_column(String(160))
    name_en: Mapped[str] = mapped_column(String(160))
    website_url: Mapped[str] = mapped_column(Text)
    feed_url: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(8))
    enabled: Mapped[bool] = mapped_column(Boolean)
    content_policy: Mapped[str] = mapped_column(String(80))
    verification: Mapped[dict] = mapped_column(JSON)
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error: Mapped[str | None] = mapped_column(Text)
    health_status: Mapped[str] = mapped_column(String(24), default="not_checked")
    etag: Mapped[str | None] = mapped_column(Text)
    last_modified: Mapped[str | None] = mapped_column(Text)
    next_poll_at: Mapped[datetime | None] = mapped_column(DateTime)


class Article(Base):
    __tablename__ = "articles"
    __table_args__ = (
        UniqueConstraint("source_id", "external_id"),
        UniqueConstraint("source_id", "canonical_url"),
        Index("ix_articles_source_hash", "source_id", "content_hash"),
        Index("ix_articles_source_published", "source_id", "published_at", "id"),
        Index("ix_articles_category_published", "category", "published_at", "id"),
        Index("ix_articles_published", "published_at", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="RESTRICT"))
    external_id: Mapped[str | None] = mapped_column(String(512))
    title: Mapped[str] = mapped_column(Text)
    excerpt: Mapped[str | None] = mapped_column(Text)
    permitted_body: Mapped[str | None] = mapped_column(Text)
    canonical_url: Mapped[str] = mapped_column(Text)
    author: Mapped[str | None] = mapped_column(String(180))
    image_url: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(32))
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    content_hash: Mapped[str] = mapped_column(String(64))
    estimated_reading_minutes: Mapped[int] = mapped_column(Integer, default=1)
    content_permission: Mapped[str] = mapped_column(String(48), default="headline_only")


class DailyEdition(Base):
    __tablename__ = "editions"
    __table_args__ = (UniqueConstraint("edition_date", "edition_type"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    edition_date: Mapped[date] = mapped_column(Date)
    edition_type: Mapped[str] = mapped_column(String(12))
    title: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class DailyEditionArticle(Base):
    __tablename__ = "edition_articles"
    __table_args__ = (UniqueConstraint("edition_id", "sort_order"),)
    edition_id: Mapped[int] = mapped_column(
        ForeignKey("editions.id", ondelete="CASCADE"), primary_key=True
    )
    article_id: Mapped[int] = mapped_column(
        ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True
    )
    sort_order: Mapped[int] = mapped_column(Integer)


class AudioAsset(Base):
    __tablename__ = "audio_assets"
    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[int | None] = mapped_column(
        ForeignKey("articles.id", ondelete="CASCADE"), unique=True
    )
    sample_id: Mapped[str | None] = mapped_column(String(80), unique=True)
    provider: Mapped[str] = mapped_column(String(80))
    voice_id: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(16))
    audio_path: Mapped[str | None] = mapped_column(Text)
    duration_seconds: Mapped[float | None] = mapped_column(Float)
    content_hash: Mapped[str] = mapped_column(String(64))
    alignment_path: Mapped[str | None] = mapped_column(Text)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class Bookmark(Base):
    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("profile_id", "article_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(Integer, default=PROFILE)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class ListeningQueue(Base):
    __tablename__ = "queue"
    # Queue IDs are API handles; a stale delete must never target a later item.
    __table_args__ = (UniqueConstraint("profile_id", "article_id"), {"sqlite_autoincrement": True})
    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(Integer, default=PROFILE)
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id", ondelete="CASCADE"))
    sort_order: Mapped[int] = mapped_column(Integer)
    added_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class ListeningProgress(Base):
    __tablename__ = "progress"
    profile_id: Mapped[int] = mapped_column(Integer, primary_key=True, default=PROFILE)
    article_id: Mapped[int] = mapped_column(
        ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True
    )
    audio_asset_id: Mapped[int | None] = mapped_column(
        ForeignKey("audio_assets.id", ondelete="SET NULL")
    )
    position_seconds: Mapped[float] = mapped_column(Float)
    completed: Mapped[bool] = mapped_column(Boolean)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class UserPreferences(Base):
    __tablename__ = "preferences"
    profile_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    language: Mapped[str] = mapped_column(String(8), default="bn")
    theme: Mapped[str] = mapped_column(String(8), default="system")
    font_size: Mapped[int] = mapped_column(Integer, default=20)
    playback_speed: Mapped[float] = mapped_column(Float, default=1)
    preferred_voice: Mapped[str | None] = mapped_column(String(80))
    preferred_categories: Mapped[list] = mapped_column(JSON, default=list)
    preferred_sources: Mapped[list] = mapped_column(JSON, default=list)
    auto_refresh: Mapped[bool] = mapped_column(Boolean, default=True)
    audio_cache_limit_mb: Mapped[int] = mapped_column(Integer, default=500)


class RefreshState(Base):
    __tablename__ = "refresh_state"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    trigger: Mapped[str | None] = mapped_column(String(24))
    result: Mapped[dict | None] = mapped_column(JSON)
