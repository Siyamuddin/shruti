from typing import Annotated, Literal, TypeAlias

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import delete, func, select, text

from .catalog import article_page, article_record, article_statement
from .categories import Category
from .http_api import DB, Limit, Offset, ResourceID, not_found, page
from .models import (
    PROFILE,
    Article,
    AudioAsset,
    Bookmark,
    ListeningProgress,
    ListeningQueue,
    UserPreferences,
    iso,
    utc_now,
)

router = APIRouter()
PositiveID: TypeAlias = Annotated[int, Field(gt=0, le=2**63 - 1, strict=True)]
QUEUE_LIMIT = 100
SPEEDS = (0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3)
VOICE_IDS = ("arif", "nabila", "farhan", "mehjabin")


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ArticleChoice(Body):
    article_id: PositiveID


class QueueOrder(Body):
    item_ids: list[PositiveID] = Field(max_length=QUEUE_LIMIT)


class ProgressChange(Body):
    audio_asset_id: PositiveID | None = None
    position_seconds: float = Field(ge=0, le=86400, strict=True)
    completed: bool = Field(default=False, strict=True)


class PreferenceChange(Body):
    language: Literal["bn", "en"] | None = None
    theme: Literal["system", "light", "dark"] | None = None
    font_size: int | None = Field(default=None, ge=14, le=36, strict=True)
    playback_speed: float | None = Field(default=None, strict=True)
    preferred_voice: Literal["arif", "nabila", "farhan", "mehjabin"] | None = None
    preferred_categories: list[Category] | None = Field(default=None, max_length=12)
    preferred_sources: list[Annotated[str, Field(max_length=80)]] | None = Field(
        default=None, max_length=30
    )
    auto_refresh: bool | None = Field(default=None, strict=True)
    audio_cache_limit_mb: int | None = Field(default=None, ge=1, le=50000, strict=True)

    @field_validator("playback_speed")
    @classmethod
    def supported_speed(cls, speed):
        if speed is not None and speed not in SPEEDS:
            raise ValueError("Unsupported playback speed")
        return speed

    @model_validator(mode="after")
    def not_null(self):
        if any(getattr(self, key) is None for key in self.model_fields_set - {"preferred_voice"}):
            raise ValueError("Only preferred_voice may be null")
        for name in ("preferred_categories", "preferred_sources"):
            value = getattr(self, name)
            if value and len(value) != len(set(value)):
                raise ValueError(f"Duplicate {name} entries")
        return self


def begin_write(db):
    # Prevent races between concurrent read-modify-write requests (e.g. reordering and adding).
    db.execute(text("BEGIN IMMEDIATE"))


def require_article(db, article_id):
    if db.get(Article, article_id) is None:
        raise not_found("Article")


@router.get("/bookmarks")
def bookmarks(db: DB, limit: Limit = 20, offset: Offset = 0):
    stmt = (
        article_statement()
        .join(Bookmark, Bookmark.article_id == Article.id)
        .where(Bookmark.profile_id == PROFILE)
        .order_by(Bookmark.created_at.desc(), Bookmark.id.desc())
    )
    return article_page(db, stmt, limit, offset)


@router.post("/bookmarks", status_code=201)
def add_bookmark(choice: ArticleChoice, db: DB, response: Response):
    begin_write(db)
    require_article(db, choice.article_id)
    row = db.scalar(select(Bookmark).filter_by(profile_id=PROFILE, article_id=choice.article_id))
    if row is None:
        row = Bookmark(article_id=choice.article_id, profile_id=PROFILE)
        db.add(row)
    else:
        response.status_code = 200
    db.commit()
    return {"id": row.id, "article_id": row.article_id, "created_at": iso(row.created_at)}


@router.delete("/bookmarks/{article_id}", status_code=204)
def remove_bookmark(article_id: ResourceID, db: DB):
    db.execute(delete(Bookmark).filter_by(profile_id=PROFILE, article_id=article_id))
    db.commit()


def queue_record(row, article):
    return {
        "id": row.id,
        "article_id": row.article_id,
        "article": article,
        "sort_order": row.sort_order,
        "added_at": iso(row.added_at),
    }


def queue_rows(db, limit, offset):
    stmt = (
        article_statement()
        .join(ListeningQueue, ListeningQueue.article_id == Article.id)
        .where(ListeningQueue.profile_id == PROFILE)
        .add_columns(ListeningQueue)
        .order_by(ListeningQueue.sort_order, ListeningQueue.id)
    )
    count = db.scalar(select(func.count(ListeningQueue.id)).filter_by(profile_id=PROFILE))
    rows = db.execute(stmt.limit(limit).offset(offset))
    return page(
        [queue_record(row[-1], article_record(row[:-1])) for row in rows], count, limit, offset
    )


@router.get("/queue")
def queue(db: DB, limit: Limit = 20, offset: Offset = 0):
    return queue_rows(db, limit, offset)


@router.post("/queue", status_code=201)
def add_queue(choice: ArticleChoice, db: DB, response: Response):
    begin_write(db)
    require_article(db, choice.article_id)
    row = db.scalar(
        select(ListeningQueue).filter_by(profile_id=PROFILE, article_id=choice.article_id)
    )
    if row is None:
        count, maximum = db.execute(
            select(func.count(ListeningQueue.id), func.max(ListeningQueue.sort_order)).filter_by(
                profile_id=PROFILE
            )
        ).one()
        if count >= QUEUE_LIMIT:
            raise HTTPException(409, "Local queue is full")
        row = ListeningQueue(
            article_id=choice.article_id,
            profile_id=PROFILE,
            sort_order=maximum + 1 if maximum is not None else 0,
        )
        db.add(row)
    else:
        response.status_code = 200
    db.commit()
    article = article_record(
        db.execute(article_statement().where(Article.id == row.article_id)).one()
    )
    return queue_record(row, article)


@router.patch("/queue")
def reorder(order: QueueOrder, db: DB):
    begin_write(db)
    rows = {row.id: row for row in db.scalars(select(ListeningQueue).filter_by(profile_id=PROFILE))}
    if set(order.item_ids) != set(rows) or len(order.item_ids) != len(rows):
        raise HTTPException(422, "item_ids must contain each current queue item exactly once")
    for sort_order, item_id in enumerate(order.item_ids):
        rows[item_id].sort_order = sort_order
    db.commit()
    return queue_rows(db, QUEUE_LIMIT, 0)


@router.delete("/queue/{item_id}", status_code=204)
def remove_queue(item_id: ResourceID, db: DB):
    db.execute(delete(ListeningQueue).filter_by(profile_id=PROFILE, id=item_id))
    db.commit()


def progress_record(row, article):
    return {
        "article_id": row.article_id,
        "audio_asset_id": row.audio_asset_id,
        "article": article,
        "position_seconds": row.position_seconds,
        "completed": row.completed,
        "updated_at": iso(row.updated_at),
    }


@router.get("/progress")
def progress(db: DB, limit: Limit = 20, offset: Offset = 0):
    stmt = (
        article_statement()
        .join(ListeningProgress, ListeningProgress.article_id == Article.id)
        .where(ListeningProgress.profile_id == PROFILE)
        .add_columns(ListeningProgress)
        .order_by(ListeningProgress.updated_at.desc(), ListeningProgress.article_id.desc())
    )
    total = db.scalar(
        select(func.count(ListeningProgress.article_id)).filter_by(profile_id=PROFILE)
    )
    rows = db.execute(stmt.limit(limit).offset(offset))
    return page(
        [progress_record(row[-1], article_record(row[:-1])) for row in rows], total, limit, offset
    )


@router.put("/progress/{article_id}")
def put_progress(article_id: ResourceID, change: ProgressChange, db: DB):
    begin_write(db)
    require_article(db, article_id)
    if change.audio_asset_id is not None:
        asset = db.get(AudioAsset, change.audio_asset_id)
        if (
            asset is None
            or asset.article_id != article_id
            or asset.is_demo
            or asset.status != "ready"
        ):
            raise HTTPException(422, "Audio asset does not belong to this story or is not ready")
        if asset.duration_seconds and change.position_seconds > asset.duration_seconds + 0.5:
            raise HTTPException(422, "Position exceeds the audio duration")
    row = db.get(ListeningProgress, (PROFILE, article_id))
    if row is None:
        row = ListeningProgress(article_id=article_id, profile_id=PROFILE)
        db.add(row)
    row.updated_at = utc_now()
    for key, value in change.model_dump().items():
        setattr(row, key, value)
    db.commit()
    article = article_record(db.execute(article_statement().where(Article.id == article_id)).one())
    return progress_record(row, article)


@router.delete("/progress", status_code=204)
def clear_progress(db: DB):
    db.execute(delete(ListeningProgress).filter_by(profile_id=PROFILE))
    db.commit()


def pref_record(prefs):
    return {key: getattr(prefs, key) for key in PreferenceChange.model_fields}


@router.get("/preferences")
def preferences(db: DB):
    return pref_record(db.get(UserPreferences, PROFILE))


@router.put("/preferences")
def put_preferences(request: Request, db: DB, change: PreferenceChange):
    if set(change.preferred_sources or ()) - request.app.state.registry.keys():
        raise HTTPException(422, "Unknown preferred source")
    begin_write(db)
    prefs = db.get(UserPreferences, PROFILE)
    for key, value in change.model_dump(exclude_unset=True).items():
        setattr(prefs, key, value)
    db.commit()
    return pref_record(prefs)
