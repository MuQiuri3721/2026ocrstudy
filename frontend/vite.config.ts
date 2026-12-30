import { defineConfig, type Plugin } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
import { VitePWA } from 'vite-plugin-pwa'
import { fileURLToPath, URL } from 'node:url'

// 构建指纹：每次 build 生成唯一 id。
// 1) 注入 index.html 的 meta 标签，让前端知道自己跑的是哪一次构建；
// 2) 产出 build-info.json，让前端能对比「服务器上的最新构建」并提示用户刷新。
// 目的：vite preview 不热更新，标签页很容易长期停留在旧构建上而无人察觉
//       （旧构建 = 旧动效 + 旧优化，体感就是「滚动卡、切页卡」）。
const buildId = new Date().toISOString().replace(/[-:.]/g, '').slice(0, 15) + '-' + Math.random().toString(36).slice(2, 8)
const currentBuildFiles = new Set<string>()

function buildStampPlugin(): Plugin {
  return {
    name: 'zhiyue-build-stamp',
    apply: 'build',
    transformIndexHtml(html) {
      return html.replace('</head>', `  <meta name="zhiyue-build-id" content="${buildId}" />\n</head>`)
    },
    generateBundle(_options, bundle) {
      currentBuildFiles.clear()
      Object.keys(bundle).forEach((file) => currentBuildFiles.add(file))
      this.emitFile({
        type: 'asset',
        fileName: 'build-info.json',
        source: JSON.stringify({ id: buildId, builtAt: new Date().toISOString() })
      })
    }
  }
}

// 说明：Vite 的 preview / dev 服务器对所有响应都发
//   Cache-Control: no-cache + ETag（已实测：/、/login、/build-info.json、
//   /assets/*.js 全部是 no-cache），所以「刷新一次就一定拿到最新构建」
//   本来就是服务端保证的，不需要额外的缓存中间件。
// 真正的问题不是缓存，而是**标签页从未被刷新过**——这由下面的构建指纹
// 与新版本提示条来解决。

export default defineConfig(({ mode }) => {
  // Capacitor Android 原生壳直接从本地 APK assets 加载静态包，关闭 Service Worker 避免双层缓存冲突
  const isCapacitorBuild = mode === 'android' || process.env.VITE_CAPACITOR === 'true'

  return {
  plugins: [
    vue(),
    tailwindcss(),
    buildStampPlugin(),
    ...(isCapacitorBuild
      ? []
      : [
          VitePWA({
            registerType: 'autoUpdate',
            includeAssets: ['pwa-icon.svg', 'pwa-192.png', 'pwa-512.png'],
            manifest: {
              name: '知阅启思',
              short_name: '知阅启思',
              description: '多模态课程文档智能研学助手',
              lang: 'zh-CN',
              theme_color: '#141E2B',
              background_color: '#141E2B',
              display: 'standalone',
              start_url: '/',
              icons: [
                {
                  src: '/pwa-icon.svg',
                  sizes: 'any',
                  type: 'image/svg+xml',
                  purpose: 'any maskable'
                },
                {
                  src: '/pwa-192.png',
                  sizes: '192x192',
                  type: 'image/png',
                  purpose: 'any'
                },
                {
                  src: '/pwa-512.png',
                  sizes: '512x512',
                  type: 'image/png',
                  purpose: 'any maskable'
                }
              ]
            },
            workbox: {
              cleanupOutdatedCaches: true,
              skipWaiting: true,
              clientsClaim: true,
              navigateFallback: '/index.html',
              navigateFallbackDenylist: [/^\/api\//, /\/build-info\.json$/],
              maximumFileSizeToCacheInBytes: 4 * 1024 * 1024,
              // 某些同步目录会保留旧哈希产物；只预缓存本次 Rollup 生成的脚本与样式，
              // 避免每次发布把历次构建都下载到用户设备。公共样卷与字体仍照常缓存。
              manifestTransforms: [async (entries) => ({
                manifest: entries.filter((entry) =>
                  !/^assets\/.*\.(?:js|css)$/.test(entry.url) || currentBuildFiles.has(entry.url)
                ),
                warnings: []
              })],
              runtimeCaching: [
                {
                  urlPattern: /^\/api\/.*/i,
                  handler: 'NetworkOnly'
                }
              ]
            }
          })
        ])
  ],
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
  }
})
