import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The built app ships inside the Python package so `rewind serve` works without Node.
export default defineConfig({
  plugins: [react()],
  base: "./",
  build: { outDir: "../py/rewind/web_dist", emptyOutDir: true, chunkSizeWarningLimit: 2000 },
  server: {
    proxy: { "/data": "http://127.0.0.1:8765" },
  },
});
