import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In Docker the API is another container, so the proxy target is configurable.
const target = process.env.VITE_PROXY_TARGET || "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": target, "/uploads": target } },
});
