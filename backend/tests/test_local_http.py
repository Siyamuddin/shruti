from fastapi.testclient import TestClient


def test_spa_fallback_does_not_hide_api_or_asset_404(tmp_path):
    from app.config import Settings
    from app.main import create_app

    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<h1>Shruti</h1>")
    (dist / "ok.js").write_text("// javascript")
    (tmp_path / "private.txt").write_text("private")
    (dist / "leak.txt").symlink_to(tmp_path / "private.txt")
    settings = Settings(data_dir=tmp_path / "data", frontend_dist=dist, scheduler_enabled=False)
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8765") as client:
        docs = client.get("/docs").text
        assert "/openapi.json" in docs and "/api/v1/articles" in docs and "https://" not in docs
        assert "Shruti" in client.get("/newspapers/some-paper").text
        assert "javascript" in client.get("/ok.js").text
        for url in ("/api/v1/bogus", "/missing.js", "/assets/wrong", "/leak.txt"):
            assert client.get(url).status_code == 404


def test_host_origin_and_peer_guard(tmp_path):
    from app.config import Settings
    from app.main import create_app

    settings = Settings(data_dir=tmp_path, scheduler_enabled=False)
    with TestClient(
        create_app(settings), base_url="http://127.0.0.1:8765", client=("127.0.0.1", 50000)
    ) as client:
        assert (
            client.get("/api/v1/health", headers={"Host": "localhost.evil:8765"}).status_code == 403
        )
        assert (
            client.post("/api/v1/bookmarks", headers={"Origin": "https://evil.example"}).json()[
                "error"
            ]["code"]
            == "forbidden"
        )
        assert (
            client.post(
                "/api/v1/does-not-exist", headers={"Origin": "http://127.0.0.1:5173"}
            ).status_code
            != 403
        )
    with TestClient(
        create_app(settings), base_url="http://127.0.0.1:8765", client=("192.0.2.1", 50000)
    ) as client:
        assert client.post("/api/v1/bookmarks").status_code == 403
