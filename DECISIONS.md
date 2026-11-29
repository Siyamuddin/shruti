# Decisions

| Decision | Reason |
| --- | --- |
| Single Uvicorn worker on `127.0.0.1:8765`, static Vite build under the same origin | Avoid extra production processes, duplicate schedulers and cross-origin application calls. A data-directory lock protects against concurrent instances. |
| SQLite WAL, Alembic, bounded pages, optional FTS5 | Low resource use; deterministic Bengali-aware retrieval with substring fallback. Mutating profile transactions serialize read-modify-write operations. |
| Code-owned source registry and plain HTTPS RSS only | No user-supplied feeds, redirects only within exact publisher hosts, and TCP pinned to a public DNS result with original TLS identity. Never crawl the article URL. |
| All verified feeds are headline-only today | RSS formatting and availability are not redistribution or adaptation licenses. Keep attributed links; discard descriptions, bodies, media, and images. |
| Asia/Dhaka 06:00 / 18:00, 12-hour publication windows | Stable Bangladesh-time editions with deterministic freshness and diversity. Unknown dates are not invented and cannot appear in an edition. |
| Tones and optional original demonstration narration are separate from news | Verify native audio controls and byte ranges without fake news or narration, external inference, or local models. |
| Single local profile | Explicit trust boundary, not authentication for a remote client. Account auth, sync and licensed narration remain later work. |
