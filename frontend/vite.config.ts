import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    // Lets the supervisor open the approval link on a phone when DASHBOARD_URL is not localhost.
    allowedHosts: process.env.DASHBOARD_URL ? [new URL(process.env.DASHBOARD_URL).hostname] : [],
    proxy: { '/api': process.env.API_TARGET ?? 'http://backend:8000' },
    // File events from a Windows drive do not reach the container, so Docker polls instead.
    watch: process.env.USE_POLLING ? { usePolling: true, interval: 700 } : undefined,
  },
  test: {
    environment: 'happy-dom',
    setupFiles: './src/test/setup.ts',
  },
})
