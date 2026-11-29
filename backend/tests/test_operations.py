import os
import socket
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]


def test_short_lived_scripts_start_refresh_status_backup_and_stop(tmp_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<h1>Production smoke</h1>")
    environ = {
        **os.environ,
        "SHRUTI_PORT": str(port),
        "SHRUTI_DATA_DIR": str(tmp_path / "runtime"),
        "SHRUTI_FRONTEND_DIST": str(dist),
        "SHRUTI_SCHEDULER_ENABLED": "false",
    }

    def run(script, *args, check=True):
        return subprocess.run(
            [str(ROOT / f"scripts/{script}.sh"), *args],
            cwd=ROOT,
            env=environ,
            capture_output=True,
            text=True,
            timeout=35,
            check=check,
        )

    try:
        assert "started" in run("start").stdout.lower()
        assert "already running" in run("start").stdout.lower()
        assert "running" in run("status").stdout.lower()
        # Prevent any network I/O while exercising the CLI and manual refresh route.
        with closing(sqlite3.connect(tmp_path / "runtime" / "shruti.sqlite3")) as db:
            db.execute("UPDATE sources SET next_poll_at='2099-01-01' WHERE enabled=1")
            db.commit()
        assert '"accepted": true' in run("refresh-news").stdout
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as client:
            assert "Production smoke" in client.get("/library").text
            assert client.get("/openapi.json").status_code == 200
            assert client.get("/api/v1/system/status").json()["scheduler_enabled"] is False
        destination = Path(run("backup").stdout.strip())
        with closing(sqlite3.connect(destination / "shruti.sqlite3")) as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert db.execute("SELECT COUNT(*) FROM sources").fetchone() == (10,)
    finally:
        stopped = run("stop", check=False)
    assert stopped.returncode == 0 and "Stopped Shruti" in stopped.stdout
    assert run("status", check=False).returncode == 1
    with socket.socket() as sock:
        assert sock.connect_ex(("127.0.0.1", port)) != 0
