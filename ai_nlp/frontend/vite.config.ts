import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In local dev, /api/* is forwarded to the FastAPI server and the /api prefix
// is stripped, exactly like Nginx does in the deployed environments.
const apiTarget = process.env.VITE_API_PROXY_TARGET ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
