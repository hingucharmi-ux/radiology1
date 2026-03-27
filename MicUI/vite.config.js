import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

function withFallback(value, fallback) {
  return value && value.trim() ? value : fallback
}

function buildProxy(target) {
  return {
    target,
    changeOrigin: true,
    secure: false,
  }
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')

  return {
    plugins: [react()],
    server: {
      proxy: {
        '/svc/intelligence': {
          ...buildProxy(withFallback(env.VITE_INTELLIGENCE_URL, 'http://127.0.0.1:8030')),
          rewrite: (path) => path.replace(/^\/svc\/intelligence/, ''),
        },
      },
    },
  }
})
