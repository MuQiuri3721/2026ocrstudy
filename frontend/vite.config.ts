import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
        changeOrigin: true
      }
    }
  },
  build: {
    emptyOutDir: true,
    rollupOptions: {
      output: {
        // 注意：不要在这里写 'echarts': ['echarts']，
        // 那会把 echarts 整包（约 1MB）强行拉进一个 chunk，
        // 让按需引入（echarts/core + 具体图表）失去意义。
        manualChunks: {
          'vue-vendor': ['vue', 'vue-router', 'pinia'],
          'element-plus': ['element-plus'],
          'katex': ['katex']
        }
      }
    }
  }
})
