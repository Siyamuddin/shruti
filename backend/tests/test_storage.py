import sqlite3
from contextlib import closing
from pathlib import Path

import pytest


def test_migrates_database_and_serves_empty_paginated_api(tmp_path):
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    settings = Settings(data_dir=tmp_path, scheduler_enabled=False)
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8765") as client:
        assert client.get("/api/v1/health").json()["status"] == "ok"
        assert client.get("/api/v1/articles?limit=3").json() == {
            "items": [],
            "total": 0,
            "limit": 3,
            "offset": 0,
        }
        assert client.get("/api/v1/sources").json()["total"] == 10
        with closing(sqlite3.connect(settings.db_path)) as db:
            assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
            assert db.execute("SELECT count(*) FROM alembic_version").fetchone() == (1,)


def test_populated_queue_upgrade_preserves_rows_constraints_and_id_high_water(tmp_path):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect, select
    from test_ingestion import NOW, spec

    from app.config import Settings
    from app.database import Database
    from app.models import Article, ListeningQueue, NewsSource
    from app.providers.news.registry import sync_registry

    db = Database(Settings(data_dir=tmp_path))
    config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    with db.engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "0003")
    sync_registry(db, {"publisher": spec()})

    with db.session.begin() as session:
        source_id = session.scalar(select(NewsSource.id))
        stories = [
            Article(
                source_id=source_id,
                title=f"Story {i}",
                canonical_url=f"https://publisher.example/story/{i}",
                category="sports",
                content_hash=str(i),
            )
            for i in range(3)
        ]
        session.add_all(stories)
        session.flush()
        session.add_all(
            (
                ListeningQueue(id=17, article_id=stories[0].id, sort_order=2, added_at=NOW),
                ListeningQueue(id=40, article_id=stories[1].id, sort_order=1, added_at=NOW),
            )
        )

    db.initialize()
    schema = inspect(db.engine)
    assert schema.get_pk_constraint("queue")["constrained_columns"] == ["id"]
    assert [c["column_names"] for c in schema.get_unique_constraints("queue")] == [
        ["profile_id", "article_id"]
    ]
    (fk,) = schema.get_foreign_keys("queue")
    assert (fk["constrained_columns"], fk["referred_table"], fk["referred_columns"], fk["options"]) == (
        ["article_id"], "articles", ["id"], {"ondelete": "CASCADE"}
    )
    with db.session.begin() as session:
        rows = list(session.scalars(select(ListeningQueue).order_by(ListeningQueue.sort_order)))
        assert [(r.id, r.profile_id, r.article_id, r.sort_order, r.added_at) for r in rows] == [
            (40, 1, stories[1].id, 1, NOW),
            (17, 1, stories[0].id, 2, NOW),
        ]
        session.delete(rows[0])
    with db.session.begin() as session:
        row = ListeningQueue(article_id=stories[2].id, sort_order=3, added_at=NOW)
        session.add(row)
        session.flush()
        assert row.id > 40
    db.engine.dispose()


@pytest.mark.parametrize("path", ["/api/v1/invalid", "/api/v1/articles/999"])
def test_structured_not_found(tmp_path, path):
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    with TestClient(
        create_app(Settings(data_dir=tmp_path, scheduler_enabled=False)),
        base_url="http://localhost:8765",
    ) as client:
        response = client.get(path)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"
