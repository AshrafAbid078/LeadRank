import { defineConfig, devices } from "@playwright/test";

const baseURL = "http://127.0.0.1:3100";

export default defineConfig({
  testDir: "./e2e",
  forbidOnly: Boolean(process.env.CI),
  use: {
    baseURL,
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: "uv run --locked python -m scripts.serve_test_api",
      cwd: "../backend",
      env: {
        APP_ORIGIN: baseURL,
        COOKIE_SECURE: "false",
        RESET_DELIVERY: "local",
        RESET_LOCAL_OUTBOX: "../.local/e2e-mail",
      },
      url: "http://127.0.0.1:8000/api/v1/health",
      timeout: 60000,
      stderr: "pipe",
    },
    {
      command:
        "node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3100",
      url: baseURL,
      timeout: 60000,
      stderr: "pipe",
    },
  ],
});
