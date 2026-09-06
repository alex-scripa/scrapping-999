import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:18080',
        changeOrigin: true,
      },
      '/swagger-ui.html': {
        target: 'http://127.0.0.1:18080',
        changeOrigin: true,
      },
      '/swagger-ui': {
        target: 'http://127.0.0.1:18080',
        changeOrigin: true,
      },
      '/v3/api-docs': {
        target: 'http://127.0.0.1:18080',
        changeOrigin: true,
      },
    },
  },
})
