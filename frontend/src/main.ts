import { createApp } from 'vue'
import { createPinia } from 'pinia'
import {
  ElButton,
  ElDialog,
  ElDrawer,
  ElInput,
  ElInputNumber,
  ElLoading,
  ElOption,
  ElOptionGroup,
  ElProgress,
  ElRadio,
  ElSelect
} from 'element-plus'
import { autoAnimatePlugin } from '@formkit/auto-animate/vue'
// 按需引入 Element Plus 组件样式（官方样式入口会自动带上 base / overlay 等依赖样式），
// 不再整包引入 ~320KB 的 index.css 与全量 812KB JS，首屏只加载实际用到的 12 个组件。
import 'element-plus/es/components/button/style/css'
import 'element-plus/es/components/input/style/css'
import 'element-plus/es/components/input-number/style/css'
import 'element-plus/es/components/select/style/css'
import 'element-plus/es/components/option/style/css'
import 'element-plus/es/components/option-group/style/css'
import 'element-plus/es/components/dialog/style/css'
import 'element-plus/es/components/drawer/style/css'
import 'element-plus/es/components/progress/style/css'
import 'element-plus/es/components/radio-group/style/css'
import 'element-plus/es/components/radio-button/style/css'
import 'element-plus/es/components/message-box/style/css'
import 'element-plus/es/components/loading/style/css'
import 'katex/dist/katex.min.css'
import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'
import '@vue-flow/controls/dist/style.css'
import 'splitpanes/dist/splitpanes.css'
import 'vue-sonner/style.css'
import '@/styles/main.css'
import '@/styles/responsive.css'
import App from './App.vue'
import router from './router'

const app = createApp(App)
app.use(createPinia())
app.use(router)
// 按需注册：与模板中实际使用的 el-* 组件一一对应（v-loading 由 ElLoading 注册）
for (const plugin of [
  ElButton,
  ElInput,
  ElInputNumber,
  ElSelect,
  ElOption,
  ElOptionGroup,
  ElDialog,
  ElDrawer,
  ElProgress,
  // ElRadio 的 install 会一并注册 ElRadioGroup / ElRadioButton（子组件为 withNoopInstall）
  ElRadio,
  ElLoading
]) {
  app.use(plugin)
}
app.use(autoAnimatePlugin)

// 渲染后端自检：软件渲染时给出根因提示（只加标记与控制台警告，不改任何既有显示）
import { reportRenderBackend } from './utils/renderBackend'
reportRenderBackend()
app.mount('#app')

if (typeof navigator !== 'undefined' && 'serviceWorker' in navigator) {
  const hadController = Boolean(navigator.serviceWorker.controller)
  let reloading = false
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    if (!hadController || reloading) return
    reloading = true
    window.location.reload()
  })
}
