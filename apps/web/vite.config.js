import { defineConfig } from "vite";
const core = "http://127.0.0.1:" + (process.env.JARVIS_PORT || "18743");
export default defineConfig({
  server: { proxy: { "/api": core, "/health": core } },
});
