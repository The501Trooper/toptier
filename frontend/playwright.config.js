import { defineConfig, devices } from '@playwright/test'

const BASE_URL = process.env.E2E_BASE_URL || 'http://localhost:8080'

export default defineConfig({
  testDir: './e2e',
  globalSetup: './e2e/global-setup.js',
  // Layout assertions are deterministic, so a retry would only ever hide a
  // flake we would rather see.
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: BASE_URL,
    storageState: './e2e/.auth.json',
    screenshot: 'only-on-failure',
  },
  projects: [
    {
      name: 'desktop',
      use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 800 } },
    },
    {
      // Deliberately a short phone: the matchup screen has to fit both
      // candidates on the smallest screen we care about, not just a tall one.
      name: 'mobile',
      use: { ...devices['Desktop Chrome'], viewport: { width: 390, height: 667 } },
    },
  ],
})
