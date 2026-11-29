from collections import Counter, defaultdict
from datetime import UTC, datetime, time, timedelta
from typing import Literal

from fastapi import APIRouter
from sqlalchemy import delete, func, select

from .catalog import article_record, article_statement
from .clock import DHAKA, utc_boundary
from .http_api import DB, Limit, Offset, page
from .models import Article, DailyEdition, DailyEditionArticle, iso

router = APIRouter()
EditionType = Literal["morning", "evening"]
SLOTS = (("morning", time(6), "আজকের সকালের সংবাদ"), ("evening", time(18), "আজকের সন্ধ্যার সংবাদ"))


def rank(rows):
    ranked = list(enumerate(rows))
    publisher_use = Counter()
    category_use = Counter()
    chosen = []
    while ranked and len(chosen) < 16:
        index, row = min(
            ranked,
            key=lambda item: (
                publisher_use[item[1].source_id] * 2 + category_use[item[1].category],
                item[0],
            ),
        )
        ranked.remove((index, row))
        chosen.append(row.id)
        publisher_use[row.source_id] += 1
        category_use[row.category] += 1
    return chosen


def build_editions(db, now: datetime):
    utc = now.replace(tzinfo=UTC) if now.tzinfo is None else now.astimezone(UTC)
    today = utc.astimezone(DHAKA).date()
    # One day of catch-up on restart/wake; publication time, not fetch time, determines membership.
    for date in (today - timedelta(days=1), today):
        for kind, local_time, title in SLOTS:
            end = utc_boundary(date, local_time)
            if end > utc.replace(tzinfo=None):
                continue
            start = end - timedelta(hours=12)
            stories = db.execute(
                select(Article.id, Article.source_id, Article.category)
                .where(Article.published_at >= start, Article.published_at < end)
                .order_by(Article.published_at.desc(), Article.id.desc())
                .limit(300)
            ).all()
            ids = rank(stories)
            row = db.scalar(select(DailyEdition).filter_by(edition_date=date, edition_type=kind))
            if row is None:
                row = DailyEdition(edition_date=date, edition_type=kind, title=title)
                db.add(row)
                db.flush()
            order = list(
                db.scalars(
                    select(DailyEditionArticle.article_id)
                    .filter_by(edition_id=row.id)
                    .order_by(DailyEditionArticle.sort_order)
                )
            )
            if order != ids:
                db.execute(delete(DailyEditionArticle).filter_by(edition_id=row.id))
                db.add_all(
                    DailyEditionArticle(edition_id=row.id, article_id=aid, sort_order=index)
                    for index, aid in enumerate(ids)
                )


def serialize(db, editions):
    groups = defaultdict(list)
    if editions:
        stmt = (
            article_statement()
            .join(DailyEditionArticle, DailyEditionArticle.article_id == Article.id)
            .add_columns(DailyEditionArticle.edition_id)
            .where(DailyEditionArticle.edition_id.in_([item.id for item in editions]))
            .order_by(DailyEditionArticle.edition_id, DailyEditionArticle.sort_order)
        )
        for row in db.execute(stmt):
            groups[row[-1]].append(article_record(row[:-1]))
    return [
        {
            "id": row.id,
            "edition_date": row.edition_date.isoformat(),
            "edition_type": row.edition_type,
            "title": row.title,
            "created_at": iso(row.created_at),
            "articles": groups[row.id],
        }
        for row in editions
    ]


@router.get("/editions")
def editions(
    db: DB, edition_type: EditionType | None = None, limit: Limit = 20, offset: Offset = 0
):
    stmt = select(DailyEdition)
    if edition_type:
        stmt = stmt.where(DailyEdition.edition_type == edition_type)
    count = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = list(
        db.scalars(
            stmt.order_by(DailyEdition.edition_date.desc(), DailyEdition.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return page(serialize(db, rows), count, limit, offset)


@router.get("/editions/today")
def today(db: DB):
    day = datetime.now(DHAKA).date()
    rows = list(db.scalars(select(DailyEdition).filter_by(edition_date=day)))
    grouped = {edition["edition_type"]: edition for edition in serialize(db, rows)}
    return {
        "edition_date": day.isoformat(),
        "morning": grouped.get("morning"),
        "evening": grouped.get("evening"),
    }
