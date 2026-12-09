import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// the FastAPI server runs on 8000, so send API calls there in dev
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/chat": "http://localhost:8000",
      "/health": "http://localhost:8000",
    },
  },
});
