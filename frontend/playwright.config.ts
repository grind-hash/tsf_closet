import { defineConfig } from "@playwright/test";

// 配布版（http://127.0.0.1:8000）など開発サーバー以外へ流すときは E2E_BASE_URL で上書きする
const baseURL = process.env.E2E_BASE_URL || "http://localhost:3000";

export default defineConfig({
  testDir: "./tests/e2e",
  testMatch: "**/*.spec.ts",
  timeout: 30_000,
  // NovelAI API rate limit (429) にならないよう、テストを直列実行する（NovelAIに負荷をかけない）
  workers: 1,
  fullyParallel: false,
  expect: {
    timeout: 5_000,
  },
  use: {
    baseURL,
    trace: "on-first-retry",
  },
});
