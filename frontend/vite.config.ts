import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In Docker the API is reachable as the `api` service, not localhost.
const apiTarget = process.env.VITE_API_PROXY ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  // Vercel sets VERCEL=1 while it builds. See src/lib/visits.ts.
  define: { __ON_VERCEL__: JSON.stringify(process.env.VERCEL === "1") },
  // Small fonts would be inlined as data: URLs, which the content security policy blocks.
  build: { assetsInlineLimit: 0 },
  server: {
    host: true,
    port: 5173,
    proxy: { "/api": apiTarget },
    // File events from a Windows host don't reach the Linux container.
    watch: { usePolling: true, interval: 300 },
  },
});
