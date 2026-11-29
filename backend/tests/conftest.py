from datetime import datetime
from hashlib import sha256

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select


@pytest.fixture
def local_app(tmp_path):
    from app.config import Settings
    from app.main import create_app

    return create_app(Settings(data_dir=tmp_path, scheduler_enabled=False))


def client_for(app):
    return TestClient(app, base_url="http://127.0.0.1:8765", client=("127.0.0.1", 55100))


@pytest.fixture
def client(local_app):
    with client_for(local_app) as client:
        yield client


@pytest.fixture
def articles(client):
    from app.models import Article, NewsSource

    values = [
        ("বাংলাদেশে বড় পরীক্ষামূলক শিরোনাম", "bangladesh", "প্রথম অনুচ্ছেদ", datetime(2026, 8, 2, 1)),
        ("ফুটবল পরীক্ষামূলক শিরোনাম", "sports", None, datetime(2026, 8, 2, 3)),
        ("বিজ্ঞান পরীক্ষামূলক শিরোনাম", "science", None, datetime(2026, 8, 1, 17)),
    ]
    with client.app.state.db.session.begin() as db:
        source = db.scalar(select(NewsSource).where(NewsSource.slug == "prothom-alo"))
        rows = [
            Article(
                source_id=source.id,
                external_id=f"fixture-{i}",
                title=title,
                canonical_url=f"https://www.prothomalo.com/test-{i}",
                excerpt=excerpt,
                category=category,
                published_at=published,
                content_hash=sha256(title.encode()).hexdigest(),
            )
            for i, (title, category, excerpt, published) in enumerate(values)
        ]
        db.add_all(rows)
    return [row.id for row in rows]
