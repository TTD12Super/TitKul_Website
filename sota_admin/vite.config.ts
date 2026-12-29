import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  base: "./",
  plugins: [react(), tailwindcss()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": {
        target: process.env.SOTA_API_PROXY_TARGET || "http://127.0.0.1:8101",
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: "../sota",
    emptyOutDir: true,
    sourcemap: false,
  },
});
