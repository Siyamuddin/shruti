import { defineConfig } from '@playwright/test';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';

const port = Number(process.env.SHRUTI_TEST_PORT || 15173);
export default defineConfig({
  testDir: './tests', workers: 2, outputDir: resolve(tmpdir(), 'shruti-playwright'),
  use: { baseURL: `http://127.0.0.1:${port}`, channel: 'chrome', viewport: { width: 1440, height: 1000 }, trace: 'retain-on-failure' },
  webServer: { command: `npm run dev -- --port ${port}`, url: `http://127.0.0.1:${port}`, reuseExistingServer: false },
});
