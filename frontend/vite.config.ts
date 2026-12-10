import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// The backend runs separately in development; proxying /api keeps the browser
// on a single origin, so there is no CORS to configure.
// Override the target with FCA_API_URL if the backend is not on :8000.
const api = process.env.FCA_API_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": { target: api, changeOrigin: true } },
  },
  build: { outDir: "dist", sourcemap: true },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
