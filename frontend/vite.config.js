import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development, /api calls go to the FastAPI server, so the browser never needs CORS
// and never sees the Groq key or Neo4j password.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
