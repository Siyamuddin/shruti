from conftest import client_for
from sqlalchemy import select


def test_bookmark_queue_progress_and_preferences_persist(client, articles):
    first, second, third = articles
    for _ in range(2):
        assert client.post("/api/v1/bookmarks", json={"article_id": first}).status_code in (
            200,
            201,
        )
    assert client.get("/api/v1/bookmarks").json()["total"] == 1
    for article_id in articles:
        assert client.post("/api/v1/queue", json={"article_id": article_id}).status_code in (
            200,
            201,
        )
    queue = client.get("/api/v1/queue").json()["items"]
    order = [row["id"] for row in reversed(queue)]
    assert client.patch("/api/v1/queue", json={"item_ids": [order[0]]}).status_code == 422
    assert client.patch("/api/v1/queue", json={"item_ids": order}).status_code == 200
    assert (
        client.put(
            f"/api/v1/progress/{first}",
            json={"position_seconds": 12.5, "completed": True, "audio_asset_id": None},
        ).status_code
        == 200
    )
    assert (
        client.put(
            "/api/v1/preferences",
            json={"theme": "dark", "auto_refresh": False, "playback_speed": 1.75},
        ).status_code
        == 200
    )
    app = client.app
    # Open fresh read sessions first; fresh lifespan persistence is covered separately.
    assert client.get(f"/api/v1/articles/{first}").json()["is_bookmarked"]
    assert client.get(f"/api/v1/articles/{third}").json()["is_queued"]
    assert [row["article_id"] for row in client.get("/api/v1/queue").json()["items"]] == [
        third,
        second,
        first,
    ]
    assert client.get("/api/v1/progress").json()["items"][0]["position_seconds"] == 12.5
    assert client.get("/api/v1/preferences").json()["playback_speed"] == 1.75
    assert client.delete(f"/api/v1/queue/{order[1]}").status_code == 204
    assert client.delete(f"/api/v1/bookmarks/{first}").status_code == 204
    assert client.delete("/api/v1/progress").status_code == 204
    from app.models import Bookmark

    with app.state.db.session() as session:
        assert session.scalar(select(Bookmark.id)) is None


def test_stale_queue_delete_does_not_remove_a_new_story(client, articles):
    first = client.post("/api/v1/queue", json={"article_id": articles[0]})
    assert first.status_code == 201
    uri = f"/api/v1/queue/{first.json()['id']}"
    assert client.delete(uri).status_code == 204

    second = client.post("/api/v1/queue", json={"article_id": articles[1]})
    assert second.status_code == 201
    assert client.delete(uri).status_code == 204
    assert [row["id"] for row in client.get("/api/v1/queue").json()["items"]] == [
        second.json()["id"]
    ]


def test_preference_values_survive_new_lifespan(local_app):
    with client_for(local_app) as client:
        assert client.put("/api/v1/preferences", json={"theme": "dark"}).status_code == 200
        for data in (
            {"playback_speed": 4},
            {"font_size": None},
            {"theme": "admin"},
            {"unknown": True},
        ):
            assert client.put("/api/v1/preferences", json=data).status_code == 422
    with client_for(local_app) as client:
        assert client.get("/api/v1/preferences").json()["theme"] == "dark"
