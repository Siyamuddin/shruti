# Verification log

## Backend implementation

- FastAPI/SQLAlchemy/Alembic and SQLite WAL: versioned catalog, Bengali-compatible search, Dhaka editions, persistent bookmarks/queue/progress/preferences, diagnostics and local audio.
- Five independently verified publisher feeds enabled for headline-and-link display. Five remain disabled after `403` responses. See [the feed audit](docs/news-sources.md).
- Shell operations: locked setup, start/stop/status, nonblocking manual refresh, integrity-checked backup, and offline tests. No login service or public exposure configured.
- `./scripts/test.sh --backend-only`: **36 passed**, Ruff clean. Starlette emitted one test-client deprecation warning for HTTPX; no runtime failure. `uv lock --check` and shell syntax/executable checks passed.

## Measured short-lived production smoke, 2026-11-29 UTC

Apple M1 (`arm64`), macOS 26.6, 8 GB RAM, CPython 3.12.13. FastAPI served the existing production Vite bundle from a test loopback port using a fresh disposable SQLite database. The harness checked `/`, `/library` (SPA fallback), OpenAPI, real startup ingestion, Bengali search, morning edition, an audio byte range, and SQLite WAL, then stopped the process and verified the listener closed.

| Measurement | Observed |
| --- | ---: |
| HTTP readiness from process launch | 9.71 s |
| Background startup refresh finished, from process launch | 11.45 s |
| Articles in fresh database | 399 distinct source-attributed headlines from 5 feeds; 0 source failures |
| Dhaka morning edition | 16 selected articles |
| SQLite database + WAL during smoke | 2,027,048 bytes |
| Three bundled WAV tones | 3,744,132 bytes |
| Backend process RSS during refresh, highest sampled | 77,840 KiB |
| Backend process RSS about one second after refresh | 25,584 KiB |
| Backend process CPU from `ps`, highest sampled / after refresh | 49.4% / 0.5% |

This is a single sampled run; it excludes the browser and is not a long-duration benchmark. Live feeds are time-dependent. Actual sleep/wake behavior was not measured. Browser and screenshot verification are separate from this backend smoke. No persistent service was left running by the smoke.

## Integrated M1 acceptance check, 2026-11-29 UTC

- `./scripts/test.sh`: 36 backend tests, Ruff, TypeScript, and 17 Playwright browser tests passed. The Playwright suite uses deterministic API fixtures. A timing-sensitive publisher navigation assertion was corrected to wait for the detail screen.
- `npm run build` generated the Vite production bundle. `./scripts/start.sh` launched the combined service in 1.77 s in this run; `lsof` verified the only application binding was `127.0.0.1:8765`.
- Real startup refresh returned 399 headlines, five enabled publishers queried and healthy, zero failures, and three local demo tracks. Immediately after refresh, the Dhaka morning edition contained 16 headlines; the evening edition was not due yet.
- `cd frontend && node scripts/smoke-live.mjs --capture` exercised actual FastAPI responses and the production UI in Chrome: Bengali search, publisher link, honest missing news audio, saved article and listening queue, WAV playback/seek/speed and mini-player persistence after navigation. It restored its library edits. No uncaught page exception was recorded.
- [Live desktop](docs/screenshots/09-live-home-desktop.png) and [live mobile](docs/screenshots/10-live-home-mobile.png) were visually reviewed. Screenshots 01–08 come from deterministic demo fixtures.
- Post-refresh sample: 14,976 KiB resident RAM and 0.1% CPU from `ps` (browser excluded). Runtime store: 5,791,780 bytes including SQLite/WAL and generated sample audio; the backup is separate. `./scripts/backup.sh` created an integrity-checked snapshot.
- No app exposure was added. Existing Tailscale Serve routes point at other local ports; do not alter those routes for this project without explicit approval.

## Final review and local rollout

- Fixed three release blockers found by independent review: publisher requests cannot replay cookies across sources; SQLite queue IDs are not reused after migration `0004`; shutdown cancels in-flight publisher requests and retries while allowing active database writes to finish. Independent re-review cleared all three.
- `./scripts/test.sh` after the fixes: **43 backend tests and 17 Playwright tests passed**, with Ruff and TypeScript clean. One existing Starlette test-client deprecation warning remains. A blocked-stream test verifies prompt shutdown; a hung OS DNS resolver and physical sleep/wake were not tested.
- Backed up the local catalog, restarted Shruti, confirmed Alembic `0004`, passed SQLite integrity and foreign-key checks, and verified that the listener remained on `127.0.0.1:8765` only.
- Repeated the unmocked Chrome smoke on the restarted app. It passed with **412 headlines, five healthy publishers, and three local demo tones**. The process used 49,776 KiB RSS at one post-start sample; the catalog and generated audio totaled 5,257,892 bytes, excluding backups. The app was left running locally for review.
