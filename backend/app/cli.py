import argparse
import fcntl
import json
import os
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import time
import wave
from contextlib import closing, contextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path
from tempfile import mkdtemp

import httpx

from .audio import import_narration, sample_catalog, within
from .config import Settings


def origin(settings):
    return f"http://127.0.0.1:{settings.port}"


def command_line(settings):
    return [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(settings.port),
        "--workers",
        "1",
        "--no-proxy-headers",
        "--lifespan",
        "on",
        "--log-level",
        settings.log_level,
        "--no-access-log",
    ]


def process_identity(pid):
    result = subprocess.run(
        ["ps", "-ww", "-p", str(pid), "-o", "lstart=", "-o", "command="],
        text=True,
        capture_output=True,
        check=False,
    )
    return (
        result.stdout.strip()
        if result.returncode == 0 and "<defunct>" not in result.stdout
        else None
    )


def pid_path(settings):
    return settings.data_dir / ".server.pid.json"


def registered_process(settings):
    try:
        record = json.loads(pid_path(settings).read_text())
        pid, identity = record["pid"], record["identity"]
        if (
            type(pid) is int
            and pid > 1
            and isinstance(identity, str)
            and " -m uvicorn app.main:app " in identity
            and process_identity(pid) == identity
        ):
            return pid, identity
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


@contextmanager
def launch_lock(settings):
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    with (settings.data_dir / ".launch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def local_request(settings, path, method="GET"):
    with httpx.Client(
        base_url=origin(settings), trust_env=False, timeout=2, follow_redirects=False
    ) as client:
        response = client.request(method, f"/api/v1{path}")
        response.raise_for_status()
        return response.json()


def start(settings, *, backend_only):
    with launch_lock(settings):
        if current := registered_process(settings):
            print(f"Already running (PID {current[0]}): {origin(settings)}")
            return
        if not backend_only and not (settings.frontend_dist / "index.html").is_file():
            raise ValueError(
                "No frontend build found. Run scripts/setup.sh (or start --backend-only)."
            )
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", settings.port))
            except OSError as exc:
                raise ValueError(
                    f"Port {settings.port} is already in use; no process was started"
                ) from exc
        log_path = settings.data_dir / "server.log"
        with log_path.open("ab") as log:
            proc = subprocess.Popen(
                command_line(settings),
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        try:
            identity = process_identity(proc.pid)
            if not identity or " -m uvicorn app.main:app " not in identity:
                raise ValueError("Could not verify Shruti process identity")
            pid_path(settings).write_text(json.dumps({"pid": proc.pid, "identity": identity}))
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline and proc.poll() is None:
                try:
                    if local_request(settings, "/health")["status"] == "ok":
                        print(f"Started Shruti (PID {proc.pid}): {origin(settings)}")
                        return
                except httpx.HTTPError:
                    time.sleep(0.15)
            raise ValueError(f"Shruti did not become ready; see {log_path}")
        except BaseException:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=3)
            pid_path(settings).unlink(missing_ok=True)
            raise


def stop(settings):
    with launch_lock(settings):
        current = registered_process(settings)
        if not current:
            pid_path(settings).unlink(missing_ok=True)
            print("Not running (no matching Shruti process)")
            return
        pid, identity = current
        with suppress(ProcessLookupError):
            os.kill(pid, signal.SIGTERM)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if process_identity(pid) != identity:
                pid_path(settings).unlink(missing_ok=True)
                print(f"Stopped Shruti (PID {pid})")
                return
            time.sleep(0.2)
        raise ValueError(f"Shruti (PID {pid}) is still shutting down; try status shortly")


def status(settings, as_json):
    process = registered_process(settings)
    if not process:
        print(
            json.dumps({"running": False})
            if as_json
            else "Not running (no matching Shruti process)"
        )
        return 1
    try:
        details = local_request(settings, "/system/status")
    except httpx.HTTPError:
        print(
            json.dumps({"running": True, "healthy": False, "pid": process[0]})
            if as_json
            else f"Running (PID {process[0]}), HTTP health unavailable"
        )
        return 2
    if as_json:
        print(
            json.dumps(
                {"running": True, "pid": process[0], "url": origin(settings), **details},
                ensure_ascii=False,
            )
        )
    else:
        print(f"Running (PID {process[0]}): {origin(settings)}")
        print(
            f"Articles: {details['article_count']} | Audio: {details['audio_count']} | Last refresh: {details['last_refresh_at'] or 'not yet'}"
        )
    return 0


def backup(settings):
    if not settings.db_path.is_file():
        raise ValueError("No database to back up; start Shruti first")
    backups = settings.data_dir / "backups"
    backups.mkdir(exist_ok=True)
    staging = Path(mkdtemp(prefix=".backup-", dir=backups))
    destination = backups / datetime.now(UTC).strftime("shruti-%Y%m%dT%H%M%S-%fZ")
    try:
        with (
            closing(
                sqlite3.connect(f"{settings.db_path.resolve().as_uri()}?mode=ro", uri=True)
            ) as source,
            closing(sqlite3.connect(staging / "shruti.sqlite3")) as target,
        ):
            source.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise ValueError("SQLite backup integrity check failed")
            assets = list(
                target.execute(
                    "SELECT audio_path FROM audio_assets WHERE is_demo = 0 AND status = 'ready'"
                )
            )
        root = settings.data_dir / "audio"
        originals = root / "samples"
        for item in sample_catalog(originals):
            name = item["id"]
            if name.endswith("-narration"):
                save_dir = staging / "audio" / "samples"
                save_dir.mkdir(parents=True, exist_ok=True)
                for suffix in (".json", ".wav"):
                    file = originals / f"{name}{suffix}"
                    if file.is_file() and not file.is_symlink():
                        shutil.copy2(file, save_dir / file.name)
        for (name,) in assets:
            if name and (original := within(root / "articles", name)):
                save_dir = staging / "audio" / "articles"
                save_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(original, save_dir / original.name)
        staging.rename(destination)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    print(destination)


def main():
    parser = argparse.ArgumentParser(prog="shruti", description="Manage the local Shruti instance")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("start").add_argument("--backend-only", action="store_true")
    commands.add_parser("stop")
    commands.add_parser("status").add_argument("--json", action="store_true")
    commands.add_parser("refresh")
    commands.add_parser("backup")
    demo = commands.add_parser("import-demo")
    demo.add_argument("sample_id")
    demo.add_argument("file", type=Path)
    demo.add_argument("--rights-note", required=True)
    demo.add_argument("--timings", type=Path)
    args = parser.parse_args()
    try:
        settings = Settings()
        if args.command == "start":
            start(settings, backend_only=args.backend_only)
        elif args.command == "stop":
            stop(settings)
        elif args.command == "status":
            return status(settings, args.json)
        elif args.command == "refresh":
            print(json.dumps(local_request(settings, "/system/refresh", "POST")))
        elif args.command == "backup":
            backup(settings)
        elif args.command == "import-demo":
            with launch_lock(settings):
                if registered_process(settings):
                    raise ValueError("Stop Shruti before importing demo narration")
                timings = json.loads(args.timings.read_text()) if args.timings else None
                if timings is not None and not isinstance(timings, list):
                    raise ValueError("Timings must be a JSON array")
                print(
                    import_narration(settings, args.sample_id, args.file, args.rights_note, timings)
                )
    except (ValueError, OSError, httpx.HTTPError, sqlite3.Error, wave.Error) as exc:
        print(f"Shruti: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
