import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The API (FastAPI) runs on port 8000. While developing, the UI runs on port 5173.
// The proxy forwards these paths to the API, so the UI can just call fetch('/health')
// and it works the same in development and once FastAPI serves the built UI.
const API = 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/health': API,
      '/ask': API, // also covers /ask/stream
    },
  },
})
