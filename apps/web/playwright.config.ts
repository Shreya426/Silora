import { defineConfig } from "@playwright/test";
const baseURL = "http://127.0.0.1:3301";
export default defineConfig({
  workers: 1,
  timeout: 60000,
  expect: { timeout: 15000 },
  testDir: "./e2e",
  use: { baseURL, channel: process.env.PLAYWRIGHT_CHANNEL },
  webServer: {
    command: "npm run dev -- --hostname 127.0.0.1 --port 3301",
    env: {
      SILORA_E2E: "1",
      FRONTEND_ORIGIN: baseURL,
      NEXT_PUBLIC_API_URL: "http://127.0.0.1:55439",
      NEXT_PUBLIC_SUPABASE_URL: "http://127.0.0.1:55439",
      NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY: "sb_publishable_fixture",
    },
    url: baseURL,
    reuseExistingServer: false,
    timeout: 120000,
  },
});
