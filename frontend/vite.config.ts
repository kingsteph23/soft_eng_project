/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// In development, Vite forwards API and admin requests to Django, so the browser only ever
// talks to one address (http://localhost:5173). That keeps the login cookie and CSRF simple,
// and matches production, where Nginx does the same job.
const backend = process.env.VITE_PROXY_TARGET ?? 'http://localhost:8000';

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    // Docker on Windows does not pass file-change events into containers; polling does.
    watch: { usePolling: process.env.VITE_USE_POLLING === 'true', interval: 300 },
    proxy: {
      '/api': backend,
      '/admin': backend,
      '/static': backend,
    },
  },
  test: {
    environment: 'node',
  },
});
