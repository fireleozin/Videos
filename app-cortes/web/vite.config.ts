import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Em desenvolvimento, /api e /midia vão para o motor Python (FastAPI) na porta 8765.
// `npm run dev:mock` (ou ?mock=1 na URL) usa dados de exemplo e dispensa o backend.
export default defineConfig({
  base: '/',
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8765',
      '/midia': 'http://localhost:8765',
    },
  },
  build: { outDir: 'dist', emptyOutDir: true, chunkSizeWarningLimit: 900 },
})
