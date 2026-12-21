import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["{core,styles,projects,scripts,src}/**/*.test.{ts,tsx}"],
    environment: "node",
    // Render-dependent checks live in scripts/ (npm run render:verify), not in unit tests.
    testTimeout: 20_000,
  },
});
