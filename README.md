# Shruti · শ্রুতি

A Bengali-first, local Bangladeshi news reader and audio-player demo. Read current attributed headlines, browse Bangladesh-time editions, save stories, and build a queue. **The bundled WAVs are synthetic test tones, not speech or news. Real news does not have narrated audio in this release.**

## Run on this Mac

Requires `uv`, Python 3.12, Node.js 22 and npm. Setup uses the locked dependency files and builds the frontend. It does not start the application or install an AI model.

```sh
cd ~/Projects/shruti
./scripts/setup.sh
./scripts/start.sh
```

Open **http://127.0.0.1:8765** on the Mac running Shruti. FastAPI serves the built frontend, same-origin API, and audio from one loopback-only process. It may take a few seconds after the first launch for the background refresh to populate the headlines. A phone's `localhost` is not the Mac. The project does not configure remote access or a public deployment.

| Command | Purpose |
| --- | --- |
| `./scripts/status.sh [--json]` | Check the managed process and its HTTP health/diagnostics. |
| `./scripts/refresh-news.sh` | Request a background refresh of eligible feeds. Poll status for completion; publisher cooldowns still apply. |
| `./scripts/backup.sh` | Create an integrity-checked SQLite snapshot under `data/backups/`; includes locally imported and managed audio, not regenerated tones. |
| `./scripts/test.sh` | Run deterministic backend tests, Ruff, frontend type checks and Playwright (requires local Google Chrome). |
| `./scripts/stop.sh` | Gracefully stop this managed Shruti instance. |

`./scripts/setup.sh --backend-only`, `./scripts/start.sh --backend-only`, and `./scripts/test.sh --backend-only` are available for backend work. For frontend development at the default backend port, start the backend and run `cd frontend && npm run dev`; Vite uses `127.0.0.1:5173` and proxies `/api`. Production does not need Vite running. OpenAPI is at `/docs` and `/openapi.json` on the backend origin.

Copy `.env.example` to `.env` only when changing defaults. Generated SQLite, WAVs, backups, and logs live under `data/` and are ignored. The default retention window is 90 days (protected library stories are retained); the managed article-audio cache defaults to 500 MB. A database snapshot is coherent while SQLite is live. Stop Shruti before a coordinated audio backup or restoring into a separate data directory; keep the old data until verifying the restored instance.

## News and local safety

On startup, every 30 minutes, at 06:00/18:00 Asia/Dhaka, or on demand, the backend considers only independently verified code-defined public publisher feeds. It respects publisher-specific polling intervals and backoff. Scheduled jobs cannot run with the Mac off/asleep; missed work is coalesced on resume and recent editions are rebuilt after refresh. News stays headline-only under the current local personal-use policy; links open the publisher's own page. No scraping, hotlinking, redistribution or narration of publisher content is authorized by the RSS audit.

- [API, responses, and local security](docs/api.md)
- [Verified feeds, disabled sources, and content policy](docs/news-sources.md)
- [Demo import and future TTS boundary](docs/tts-integration.md)
- [Implementation progress and verification](PROGRESS.md)

## Optional live browser check

With the app already running and startup refresh complete, run `cd frontend && node scripts/smoke-live.mjs` from the project root. Add `--capture` to save desktop and mobile screenshots under `docs/screenshots/`. This check needs at least three currently healthy, populated feeds and a Bengali default profile; it uses installed Chrome and removes the new bookmark and queue entry it creates. Run it while nobody else is editing the same library.
