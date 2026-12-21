import { defineConfig, devices } from '@playwright/test';

/**
 * Playwright E2E config — docs/backlog.md line 184.
 *
 * Runs against the running docker compose stack; the web container is bound
 * to 127.0.0.1:${WEB_PORT:-80} in docker-compose.yml. Override with
 * E2E_BASE_URL to point at a hosted environment (staging over Tailscale).
 *
 * Chromium only — one browser is enough for a happy-path smoke, and keeps
 * `npm run e2e:install` to one download.
 */
const PORT = process.env.WEB_PORT ?? '80';
const BASE_URL = process.env.E2E_BASE_URL ?? `http://localhost:${PORT}`;

export default defineConfig({
  testDir: './e2e',
  // Serial for readability: the planner test assigns a job the field test then
  // expects to see. Flakiness from the backend is easier to tell apart this way.
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 2 : 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  timeout: 30_000,
  expect: { timeout: 10_000 },

  use: {
    baseURL: BASE_URL,
    ignoreHTTPSErrors: true,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },

  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
});
