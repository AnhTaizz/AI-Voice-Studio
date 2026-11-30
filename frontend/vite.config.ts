import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
export default defineConfig({
  envPrefix: [], // Credentials are backend-only, including accidental VITE_* variables.
  plugins: [react()],
  server: { host: "127.0.0.1", proxy: { "/api": "http://127.0.0.1:7864" } },
});
