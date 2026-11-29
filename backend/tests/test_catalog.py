import pytest
from sqlalchemy import text


@pytest.mark.parametrize(
    "q,ids",
    [
        ("ব\u09dc", [0]),
        ("প্রথম অনুচ্ছেদ", [0]),
        ("Prothom Alo", [1, 0, 2]),
        ("বিজ্ঞান", [2]),
        ("sports", [1]),
        ('" OR * --', []),
    ],
)
def test_search_catalog_fields(client, articles, q, ids):
    q = q.replace("\u09dc", "ড়")
    result = client.get("/api/v1/search", params={"q": q})
    assert result.status_code == 200
    assert [row["id"] for row in result.json()["items"]] == [articles[i] for i in ids]


def test_normalized_search_works_without_fts5(client, articles):
    with client.app.state.db.engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS articles_fts"))
    result = client.get("/api/v1/search", params={"q": "বড়"})
    assert [item["id"] for item in result.json()["items"]] == [articles[0]]


def test_filter_dates_in_dhaka_and_paginate(client, articles):
    result = client.get(
        "/api/v1/sources/prothom-alo/articles",
        params={"date_from": "2026-08-02", "date_to": "2026-08-02", "limit": 1},
    )
    assert result.json()["total"] == 2
    assert result.json()["items"][0]["id"] == articles[1]
    result = client.get("/api/v1/articles", params={"category": "sports"})
    assert result.json()["items"][0]["id"] == articles[1]
    assert len(client.get("/api/v1/categories").json()["items"]) == 12
    assert client.get("/api/v1/articles?limit=0").json()["error"]["code"] == "validation_error"
    assert client.get("/api/v1/articles?date_from=2026-08-02&date_to=2026-01-01").status_code == 422
