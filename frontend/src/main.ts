import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import { autoAnimatePlugin } from '@formkit/auto-animate/vue'
import 'element-plus/dist/index.css'
import 'katex/dist/katex.min.css'
import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'
import '@vue-flow/controls/dist/style.css'
import 'splitpanes/dist/splitpanes.css'
import 'vue-sonner/style.css'
import '@/styles/main.css'
import '@/styles/motion.css'
import App from './App.vue'
import router from './router'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(ElementPlus)
app.use(autoAnimatePlugin)
app.mount('#app')
