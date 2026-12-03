import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  reporter: "list",
  use: { ...devices["Desktop Chrome"], baseURL: "http://127.0.0.1:3199" },
  webServer: {
    command: "npm run dev -- --hostname 127.0.0.1 --port 3199",
    url: "http://127.0.0.1:3199",
    env: { AEGISFS_PLAYWRIGHT: "1" },
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
