import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";
import type { Plugin } from "vite";

const apiFallbackBlocker = (): Plugin => ({
  name: "api-fallback-blocker",
  configureServer(server) {
    server.middlewares.use((request, response, next) => {
      const url = (request as { url?: string }).url ?? "";
      if (url === "/api" || url.startsWith("/api/")) {
        response.statusCode = 404;
        response.setHeader("content-type", "application/json; charset=utf-8");
        response.end(JSON.stringify({ detail: "not_found" }));
        return;
      }

      next();
    });
  },
  configurePreviewServer(server) {
    server.middlewares.use((request, response, next) => {
      const url = (request as { url?: string }).url ?? "";
      if (url === "/api" || url.startsWith("/api/")) {
        response.statusCode = 404;
        response.setHeader("content-type", "application/json; charset=utf-8");
        response.end(JSON.stringify({ detail: "not_found" }));
        return;
      }

      next();
    });
  },
});

export default defineConfig({
  plugins: [apiFallbackBlocker(), react()],
  test: {
    environment: "jsdom",
    exclude: ["e2e/**", "node_modules/**", "dist/**"],
    setupFiles: "./src/test/setup.ts",
  },
});
