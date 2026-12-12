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
    watch: {
      // 编辑器保存时的临时目录会触发 Windows EBUSY，直接忽略掉
      ignored: ['**/.*.tmpdir/**', '**/*.tmp', '**/.tmp/**']
    },
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
        changeOrigin: true
      }
    }
  },
  // 生产构建本地预览（npm run preview）同样需要把 /api 转发到后端
  preview: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8080',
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
