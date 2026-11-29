# MVP implementation plan

The approved private Google Doc is the controlling scope; this working checklist does not replace it.

1. Establish the local repository, constraints, and stable versioned API contract.
2. Audit first-party publisher feeds independently; enable only recent Bengali RSS with exact host allowlists and documented local content handling.
3. Build the SQLite WAL data model, migrations, feed processing, search, Dhaka editions, and persistent library flows in test-first slices.
4. Expose authorized local demo audio, byte ranges, and a no-inference provider boundary. Keep real news unavailable for listening.
5. Implement the Bengali-first React app and its responsive reader, library, and persistent audio controls. Build static assets and serve them through FastAPI.
6. Verify offline tests, live feed refresh, short-lived browser/production operation, resource usage, and local-only startup/stop. Record limitations rather than simulating results.
