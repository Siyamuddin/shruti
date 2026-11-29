# Shruti frontend

The local production origin is `http://127.0.0.1:8765`. The Vite dev server binds to `127.0.0.1:5173` and proxies `/api` to that backend. Install dependencies with the lockfile and Node 22. From this directory:

```sh
export npm_config_cache="$PWD/.npm-cache"
npm ci
npm run dev
npm run typecheck
npm run build
npm test
SHRUTI_CAPTURE=1 npm test -- tests/screenshots.spec.ts
```

Playwright launches the installed Google Chrome (`channel: 'chrome'`) and a separate Vite server on port 15173 by default. `SHRUTI_TEST_PORT` overrides that port. Tests mock the API and use a WAV fixture with byte ranges to test native playback; they are not live-source or production integration tests. Set `TMPDIR` to a writable scratch directory if needed; test output is stored in `shruti-playwright` under that directory. `SHRUTI_CAPTURE=1` writes the eight review PNGs to `../docs/screenshots/`.

There are no runtime external fonts, scripts, or article images. Follow preferences do not enable publisher feeds. Demo audio and fictional planned voices are never presented as speech synthesis or as audio for real news.
