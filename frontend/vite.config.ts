import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    vue(),
    vueDevTools(),
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    // Listen on all network interfaces so other devices on the wifi can connect
    host: true,
    // Forward /api/* to the backend, so the browser never has to reach port 8742 directly
    proxy: {
      '/api': {
        target: 'http://localhost:8742',
        // WebSockets too, e.g. streaming the microphone to the backend's wake word listener
        ws: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
