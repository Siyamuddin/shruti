from datetime import date, timedelta
from typing import Annotated, TypeAlias

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import aliased

from .categories import CATEGORIES, Category, normalize
from .clock import utc_boundary
from .http_api import DB, Limit, Offset, ResourceID, not_found, page
from .models import PROFILE, Article, AudioAsset, Bookmark, ListeningQueue, NewsSource, iso

router = APIRouter()


def article_statement():
    saved = (
        select(Bookmark.id)
        .where(Bookmark.article_id == Article.id, Bookmark.profile_id == PROFILE)
        .correlate(Article)
        .exists()
    )
    queued = (
        select(ListeningQueue.id)
        .where(ListeningQueue.article_id == Article.id, ListeningQueue.profile_id == PROFILE)
        .correlate(Article)
        .exists()
    )
    audio = aliased(AudioAsset)
    audio_status = (
        select(audio.status)
        .where(audio.article_id == Article.id, audio.is_demo.is_(False))
        .correlate(Article)
        .scalar_subquery()
    )
    return select(Article, NewsSource, saved, queued, audio_status).join(
        NewsSource, Article.source_id == NewsSource.id
    )


def article_record(row):
    article, source, saved, queued, audio_status = row
    return {
        "id": article.id,
        "title": article.title,
        "excerpt": article.excerpt,
        "permitted_body": article.permitted_body,
        "canonical_url": article.canonical_url,
        "author": article.author,
        "image_url": article.image_url,
        "category": article.category,
        "published_at": iso(article.published_at),
        "fetched_at": iso(article.fetched_at),
        "estimated_reading_minutes": article.estimated_reading_minutes,
        "content_permission": article.content_permission,
        "source_slug": source.slug,
        "source_name_bn": source.name_bn,
        "audio_status": audio_status or "unavailable",
        "is_bookmarked": saved,
        "is_queued": queued,
    }


def article_page(db, stmt, limit, offset):
    count = db.scalar(
        select(func.count()).select_from(
            stmt.with_only_columns(Article.id, maintain_column_froms=True).order_by(None).subquery()
        )
    )
    return page(
        [article_record(row) for row in db.execute(stmt.limit(limit).offset(offset))],
        count,
        limit,
        offset,
    )


def newest(stmt):
    return stmt.order_by(Article.published_at.desc(), Article.id.desc())


@router.get("/health")
def health(db: DB):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}


def source_record(source, count, spec=None, *, detail=False):
    result: dict[str, object] = {
        "id": source.id,
        "slug": source.slug,
        "name_bn": source.name_bn,
        "name_en": source.name_en,
        "website_url": source.website_url,
        "language": source.language,
        "enabled": bool(spec and spec.enabled and source.enabled),
        "content_policy": source.content_policy,
        "verification": source.verification,
        "article_count": count,
        "health_status": source.health_status,
        "last_fetched_at": iso(source.last_fetched_at),
        "last_success_at": iso(source.last_success_at),
    }
    if detail:
        result.update(
            feed_url=source.feed_url,
            last_error=source.last_error,
            next_poll_at=iso(source.next_poll_at),
            allowed_feed_hosts=spec.allowed_feed_hosts if spec else [],
            allowed_article_hosts=spec.allowed_article_hosts if spec else [],
        )
    return result


def source_statement():
    count = (
        select(func.count(Article.id)).where(Article.source_id == NewsSource.id).scalar_subquery()
    )
    return select(NewsSource, count)


@router.get("/sources")
def sources(
    request: Request, db: DB, enabled: bool | None = None, limit: Limit = 20, offset: Offset = 0
):
    specs = request.app.state.registry
    active = [s.slug for s in specs.values() if s.enabled]
    stmt = source_statement()
    if enabled is True:
        stmt = stmt.where(NewsSource.slug.in_(active), NewsSource.enabled.is_(True))
    elif enabled is False:
        stmt = stmt.where(~NewsSource.slug.in_(active) | NewsSource.enabled.is_(False))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.execute(stmt.order_by(NewsSource.id).limit(limit).offset(offset))
    return page([source_record(s, c, specs.get(s.slug)) for s, c in rows], total, limit, offset)


@router.get("/sources/{slug}")
def source_detail(slug: str, request: Request, db: DB):
    row = db.execute(source_statement().where(NewsSource.slug == slug)).one_or_none()
    if row is None:
        raise not_found("Source")
    return source_record(*row, request.app.state.registry.get(slug), detail=True)


SearchQuery: TypeAlias = Annotated[str, Query(min_length=1, max_length=160)]
FilterDate: TypeAlias = Annotated[date, Query(ge=date(1995, 1, 1), le=date(2100, 1, 1))]


def filters(
    category: Category | None = None,
    q: SearchQuery | None = None,
    date_from: FilterDate | None = None,
    date_to: FilterDate | None = None,
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    return category, q, date_from, date_to


Filters: TypeAlias = Annotated[tuple, Depends(filters)]


def text_filter(db, stmt, q):
    cleaned = normalize(q).casefold()
    if not cleaned or not any(c.isalnum() for c in cleaned):
        raise HTTPException(422, "Search must contain letters or numbers")
    fts = db.scalar(text("SELECT 1 FROM sqlite_master WHERE name='articles_fts' AND type='table'"))
    if fts:
        literal = '"' + cleaned.replace('"', '""') + '"*'
        index = text("SELECT rowid FROM articles_fts WHERE articles_fts MATCH :query").bindparams(
            query=literal
        )
        matched = stmt.where(Article.id.in_(index))
        if db.execute(matched.limit(1)).first():
            return matched
    categories = [
        slug
        for slug, bn, en in CATEGORIES
        if any(cleaned in value.casefold() for value in (slug, bn, en))
    ]
    return stmt.where(
        or_(
            Article.title.contains(cleaned, autoescape=True),
            Article.excerpt.contains(cleaned, autoescape=True),
            NewsSource.name_bn.contains(cleaned, autoescape=True),
            func.lower(NewsSource.name_en).contains(cleaned, autoescape=True),
            Article.category.in_(categories),
        )
    )


def filtered(db, stmt, chosen):
    category, q, start, end = chosen
    if category and category != "latest":
        stmt = stmt.where(Article.category == category)
    if start:
        stmt = stmt.where(Article.published_at >= utc_boundary(start))
    if end:
        stmt = stmt.where(Article.published_at < utc_boundary(end + timedelta(days=1)))
    return text_filter(db, stmt, q) if q else stmt


@router.get("/articles")
def articles(
    db: DB,
    chosen: Filters,
    limit: Limit = 20,
    offset: Offset = 0,
    source_slug: Annotated[str | None, Query(max_length=80)] = None,
):
    stmt = article_statement()
    if source_slug:
        stmt = stmt.where(NewsSource.slug == source_slug)
    return article_page(db, newest(filtered(db, stmt, chosen)), limit, offset)


@router.get("/sources/{slug}/articles")
def source_articles(slug: str, db: DB, chosen: Filters, limit: Limit = 20, offset: Offset = 0):
    if db.scalar(select(NewsSource.id).where(NewsSource.slug == slug)) is None:
        raise not_found("Source")
    stmt = filtered(db, article_statement().where(NewsSource.slug == slug), chosen)
    return article_page(db, newest(stmt), limit, offset)


@router.get("/search")
def search(db: DB, q: SearchQuery, limit: Limit = 20, offset: Offset = 0):
    return article_page(db, newest(text_filter(db, article_statement(), q)), limit, offset)


@router.get("/categories")
def categories():
    return {"items": [{"slug": slug, "name_bn": bn, "name_en": en} for slug, bn, en in CATEGORIES]}


@router.get("/articles/{article_id}")
def article_detail(article_id: ResourceID, db: DB):
    row = db.execute(article_statement().where(Article.id == article_id)).one_or_none()
    if row is None:
        raise not_found("Article")
    return article_record(row)
