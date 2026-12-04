import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const apiTarget = loadEnv(mode, ".", "API_PROXY_TARGET").API_PROXY_TARGET || "http://localhost:8000";

  return {
    plugins: [react()],
    server: {
      host: "127.0.0.1",
      port: 5173,
      fs: { allow: ["../"] },
      proxy: { "/api": apiTarget, "/health": apiTarget },
    },
    build: { target: "es2020" },
  };
});
