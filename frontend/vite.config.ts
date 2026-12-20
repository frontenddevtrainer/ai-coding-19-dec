import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    // App Gateway jaise hi local mein bhi /api backend par jaata hai.
    proxy: { "/api": "http://localhost:8000" },
  },
});
