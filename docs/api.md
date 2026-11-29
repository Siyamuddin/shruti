# Shruti local API contract

This is the shared backend/frontend contract for the MVP. The production-local
origin is `http://127.0.0.1:8765`; Vite development runs on
`http://127.0.0.1:5173` and proxies `/api` to port 8765. All application APIs
are rooted at `/api/v1`. Dates are RFC 3339 strings in UTC unless a field is a
plain Bangladesh edition date (`YYYY-MM-DD`).

## Source registry

The code-owned registry is
`backend/app/providers/news/sources.json`. It is the only configuration from
which network feed targets may be selected. The registry contains ten planned
publishers. `docs/news-sources.md` records the independent verification. Five
exact first-party RSS feeds are enabled for local headline reading; five are
disabled after unsuccessful checks. `feed_url` is a JSON string or `null`.

Each registry item has this schema:

```json
{
  "slug": "stable-kebab-case-id",
  "name_bn": "publisher name in Bengali",
  "name_en": "publisher name in English",
  "website_url": "https://publisher.example/",
  "feed_url": "https://publisher.example/feed/",
  "allowed_feed_hosts": ["publisher.example"],
  "allowed_article_hosts": ["publisher.example"],
  "language": "bn",
  "enabled": false,
  "content_policy": "headlines_only",
  "verification": {
    "status": "unverified",
    "verified_at": null,
    "notes": "candidate only; independent verification required"
  }
}
```

`verification.status` is one of `unverified`, `verified`, or `failed`.
`enabled` may become true only after independent verification. Registry sync is
additive/conservative: a database source already marked successfully verified
is never downgraded by an unverified/failed seed row. Live fetch always requires
an enabled, currently verified registry entry with a matching exact feed URL;
a stale database row cannot enable network access. Content policies are
`headlines_only` (all enabled feeds today) and
`headlines_and_permitted_excerpts_only` (reserved for documented permission).
No live publisher has an excerpt, body, photo or speech grant in the registry.

## Common shapes

Every paginated collection is exactly:

```json
{"items": [], "total": 0, "limit": 20, "offset": 0}
```

Defaults are `limit=20&offset=0`; `limit` is in `1..100`. Errors are:

```json
{"error":{"code":"not_found","message":"Article not found","details":null}}
```

The article summary/detail shape is:

```json
{
  "id": 42,
  "title": "বাংলা শিরোনাম",
  "excerpt": "অনুমোদিত সংক্ষিপ্ত অংশ অথবা null",
  "permitted_body": null,
  "canonical_url": "https://publisher.example/story",
  "author": null,
  "image_url": null,
  "category": "bangladesh",
  "published_at": "2026-01-02T03:04:05Z",
  "fetched_at": "2026-01-02T03:05:00Z",
  "estimated_reading_minutes": 1,
  "content_permission": "headline_excerpt",
  "source_slug": "publisher",
  "source_name_bn": "প্রকাশক",
  "audio_status": "unavailable",
  "is_bookmarked": false,
  "is_queued": false
}
```

`audio_status` is one of `unavailable`, `pending`, `generating`, `ready`,
`failed`, or `cancelled`. Article endpoints never synthesize bodies, images, or
audio.

Categories use `{slug,name_bn,name_en}`. The stable slugs are `latest`,
`bangladesh`, `politics`, `international`, `economy`, `sports`, `technology`,
`entertainment`, `health`, `education`, `science`, and `opinion`.

Sources include their registry/model fields plus `article_count`. Feed URLs and
operational errors are included on source detail/system diagnostics, not needed
for article cards.

## Published routes

Read-only:

- `GET /api/v1/health`
- `GET /api/v1/sources` — paginated; optional `enabled`
- `GET /api/v1/sources/{slug}`
- `GET /api/v1/sources/{slug}/articles` — paginated; optional `category`, `q`,
  `date_from`, `date_to`
- `GET /api/v1/articles` — paginated; optional `source_slug`, `category`, `q`,
  `date_from`, `date_to`; newest first
- `GET /api/v1/articles/{id}`
- `GET /api/v1/search?q=...` — paginated article results
- `GET /api/v1/categories` — `{"items":[...]}` (small stable vocabulary; not
  paginated)
- `GET /api/v1/editions` — paginated; optional `edition_type=morning|evening`
- `GET /api/v1/editions/today`
- `GET /api/v1/bookmarks` — paginated articles
- `GET /api/v1/queue` — paginated queue items
- `GET /api/v1/progress` — paginated progress records
- `GET /api/v1/audio/samples` — must be registered before the dynamic audio
  route; returns demo records with `id,title,description,duration_seconds,`
  `audio_url,is_demo` and optional `paragraph_timings`
- `GET /api/v1/audio/samples/{sample_id}/file` — local WAV with byte ranges
- `GET /api/v1/audio/{article_id}` — status/metadata; actual news defaults to
  `unavailable`
- `GET /api/v1/voices`
- `GET /api/v1/preferences`
- `GET /api/v1/system/status`

Loopback-only mutations (trusted `Host` plus browser `Origin` validation):

- `POST /api/v1/bookmarks` with `{"article_id":42}`
- `DELETE /api/v1/bookmarks/{article_id}`
- `POST /api/v1/queue` with `{"article_id":42}`
- `PATCH /api/v1/queue` with `{"item_ids":[9,4,12]}` (the complete queue,
  exactly once each, in desired order)
- `DELETE /api/v1/queue/{item_id}`
- `PUT /api/v1/progress/{article_id}` with
  `{"audio_asset_id":null,"position_seconds":12.5,"completed":false}`
- `PUT /api/v1/preferences` with any preference fields to update
- `POST /api/v1/system/refresh` (only enabled, independently verified sources)

Browser mutations accept origins `http://127.0.0.1:8765`,
`http://localhost:8765`, `http://127.0.0.1:5173`, and
`http://localhost:5173`. Non-browser local clients may omit `Origin`, but their
`Host` must still be a loopback name/address on the configured local port.

## Local audio and future clients

Sample `audio_url` values are same-origin API paths, never external URLs. A
sample title/description conspicuously says it is a synthetic WAV test tone and
not speech or news. Optional paragraph timing items are
`{paragraph_index,start_seconds,end_seconds}` and apply only to the original
demo passage shipped with that sample.

There is no authentication in the single-profile local MVP. A future remote or
mobile deployment must add authenticated profiles, authorization on every
personal-data mutation, TLS, synchronization conflict metadata, and background
audio download/expiry rules; the local Host/Origin guard is not a substitute
for remote authentication.

## Collection and mutation details

- Date filters are inclusive Dhaka calendar dates. Unknown publication time is
  `null`, sorts after known dates, and is excluded by date filters and editions.
  `category=latest` means any category. Search uses escaped literal phrase/prefix
  matching when SQLite has Bengali-aware FTS5, with a substring fallback.
- An edition is `{id,edition_date,edition_type,title,created_at,articles}`.
  `GET /editions/today` returns `{edition_date,morning,evening}`; slots not
  materialized yet are `null`. Empty materialized editions have `articles:[]`.
- Bookmark and queue insertion are idempotent (`201` on creation, `200` if
  already present). A queue record is `{id,article_id,sort_order,added_at,article}`.
  Queue size is capped at 100 and reorder requires the complete list. Queue and
  bookmark deletion are idempotent `204`.
- Progress returns `{article_id,audio_asset_id,position_seconds,completed,updated_at,article}`.
  `DELETE /progress` clears persisted story listening history (`204`). Demo
  position is a client-side concern. A supplied asset ID must be ready and
  belong to the story; `null` is allowed.
- Preference fields: `language` (`bn`/`en`), `theme` (`system`/`light`/`dark`),
  `font_size` (14–36), `playback_speed` (0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3),
  `preferred_voice` (planned ID or `null`), `preferred_categories` (category slugs),
  `preferred_sources` (registry slugs), `auto_refresh`, and `audio_cache_limit_mb`
  (decimal MB, 1–50,000). Source preferences never enable a network target.
- `POST /system/refresh` queues work (`202`, `accepted:true`) or indicates an
  already-running request (`200`, `accepted:false`). Poll `/system/status`
  until `refresh_running:false` and inspect `last_refresh_at`/`last_refresh`
  before invalidating catalog views. A publisher cooldown may result in skipped
  sources. Diagnostics also expose `backend`, `database`, `scheduler`, `counts`,
  `storage`, `sources`, and `recent_errors`; source detail includes `next_poll_at`.
- Files support GET/HEAD with `audio/wav`, `Accept-Ranges: bytes`, and one closed,
  open-ended, or suffix byte range (`206`). Unsatisfiable or multi-range
  requests are structured `416` responses. Actual article file paths remain
  internal; `GET /audio/{article_id}/file` returns `404` for missing audio.
- OpenAPI is served at `/openapi.json`; `/docs` is a local, no-CDN route index
  that links to that schema.
  The React client itself does not rely on cross-origin requests. The Vite
  proxy preserves the approved origin; no arbitrary CORS origins are granted.
