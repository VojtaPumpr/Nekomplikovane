import { defineConfig, devices } from "@playwright/test";

// E2E smoke against a running app: in-memory backend + seed (fake LLM fixtures).
// Started automatically unless E2E_BASE_URL points to an already running app.
const external = process.env.E2E_BASE_URL;

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  retries: 0,
  workers: 1, // tests share one seeded backend
  fullyParallel: false,
  use: { baseURL: external ?? "http://localhost:5174", trace: "off" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
  webServer: external
    ? undefined
    : [
        {
          command: "bash ../scripts/e2e_backend.sh",
          url: "http://localhost:8001/api/health",
          reuseExistingServer: false,
          timeout: 120_000,
        },
        {
          command: "npx vite --port 5174 --strictPort",
          url: "http://localhost:5174",
          env: { VITE_API_PROXY: "http://localhost:8001" },
          reuseExistingServer: false,
          timeout: 120_000,
        },
      ],
});
