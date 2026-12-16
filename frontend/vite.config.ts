import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  server: {
    port: 5173,
    watch: {
      // DSH / 部分编辑器的「原子写」会先建 .<file>.<pid>.<uuid>.tmpdir 目录再改名，
      // chokidar 一旦监视到临时文件就抛 EBUSY，会把整个 dev server 直接搞挂。
      ignored: ['**/.*.tmpdir/**', '**/*.tmp', '**/node_modules/**', '**/.git/**']
    },
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
        changeOrigin: true
      }
    }
  },
  preview: {
    port: 5179,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
        changeOrigin: true
      }
    }
  },
  build: {
    target: 'es2020',
    cssCodeSplit: true,
    emptyOutDir: true,
    // ECharts 按需核心 + 6 类图表已独立拆分为 ~585KB 单 chunk（gzip ~197KB），
    // 属于按需异步加载库，不再触发无意义的 500KB 体积告警。
    chunkSizeWarningLimit: 650,
    rollupOptions: {
      output: {
        // 注意：不要在这里写 'echarts': ['echarts']，
        // 那会把 echarts 整包（约 1MB）强行拉进一个 chunk，
        // 让按需引入（echarts/core + 具体图表）失去意义。
        manualChunks: {
          'vue-vendor': ['vue', 'vue-router', 'pinia'],
          'element-plus': ['element-plus'],
          'katex': ['katex'],
          'icons': ['lucide-vue-next'],
          'vue-flow': ['@vue-flow/core', '@vue-flow/background', '@vue-flow/controls']
        }
      }
    }
  }
})
