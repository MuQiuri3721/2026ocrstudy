import { createRouter, createWebHistory } from 'vue-router'
import AppLayout from '@/layouts/AppLayout.vue'
import { useAuthStore } from '@/stores/auth'
import { isNativeApp } from '@/utils/nativeBridge'

const APP_TITLE = '知阅启思'

function safeRedirectTarget(raw: unknown): string {
  if (typeof raw !== 'string') return '/dashboard'
  const trimmed = raw.trim()
  if (!trimmed.startsWith('/') || trimmed.startsWith('//') || trimmed.startsWith('/login')) {
    return '/dashboard'
  }
  return trimmed
}

const router = createRouter({
  history: createWebHistory(),
  // 路由切换回到页面顶部；浏览器前进/后退时恢复原滚动位置
  scrollBehavior(to, _from, savedPosition) {
    if (savedPosition) return savedPosition
    if (to.hash) return { el: to.hash, top: 72 }
    return { top: 0 }
  },
  routes: [
    {
      path: '/',
      name: 'home',
      component: () => import('@/views/home/HomeView.vue'),
      meta: { public: true, title: '首页' }
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/login/LoginView.vue'),
      meta: { public: true, title: '登录' }
    },
    {
      path: '/report/:taskId',
      name: 'report',
      component: () => import('@/views/report/ReportView.vue'),
      meta: { title: '打印级诊断报告' }
    },
    {
      path: '/_workspace',
      component: AppLayout,
      redirect: '/dashboard',
      children: [
        {
          path: '/dashboard',
          name: 'dashboard',
          component: () => import('@/views/dashboard/DashboardView.vue'),
          meta: { title: '学情诊断看板' }
        },
        {
          path: '/chat',
          name: 'chat',
          component: () => import('@/views/chat/ChatView.vue'),
          meta: { title: 'AI 学科对话' }
        },
        {
          path: '/upload',
          name: 'upload',
          component: () => import('@/views/upload/UploadView.vue'),
          meta: { title: '上传与解析' }
        },
        {
          path: '/task/:id',
          name: 'task-detail',
          component: () => import('@/views/task/TaskDetailView.vue'),
          meta: { title: '试卷归因台' }
        },
        {
          path: '/review',
          name: 'review',
          component: () => import('@/views/review/ReviewView.vue'),
          meta: { title: 'FSRS 今日复习' }
        },
        {
          path: '/history',
          name: 'history',
          component: () => import('@/views/history/HistoryView.vue'),
          meta: { title: '历史试卷台账' }
        },
        {
          path: '/profile',
          name: 'profile',
          component: () => import('@/views/profile/ProfileView.vue'),
          meta: { title: '个人认知画像' }
        },
        {
          path: '/knowledge',
          name: 'knowledge',
          component: () => import('@/views/knowledge/KnowledgeView.vue'),
          meta: { title: '双链知识库' }
        }
      ]
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/views/error/NotFoundView.vue'),
      meta: { public: true, title: '页面未找到' }
    }
  ]
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  // Android 原生 App 冷启动不展示网页宣传落地页，直接进入登录页或工作台，避免误点「离线体验」以为在跑真机 AI
  if (to.path === '/' && isNativeApp()) {
    return auth.isAuthenticated ? '/dashboard' : '/login'
  }
  if (!to.meta.public && !auth.isAuthenticated) {
    return {
      path: '/login',
      query: to.fullPath && to.fullPath !== '/' ? { redirect: to.fullPath } : undefined
    }
  }
  if (to.path === '/login' && auth.isAuthenticated && !auth.demoMode && to.query.force !== '1') {
    return safeRedirectTarget(to.query.redirect)
  }
  return true
})

// 同步浏览器标签页标题，便于多标签与历史记录辨识
router.afterEach((to) => {
  const title = typeof to.meta.title === 'string' ? to.meta.title : ''
  document.title = title ? `${title} · ${APP_TITLE}` : APP_TITLE
})

// 生产环境重新构建后若旧标签页请求到已过期的懒加载 chunk，自动平滑刷新加载新包
router.onError((err, to) => {
  const msg = String(err?.message || err || '')
  if (/Failed to fetch dynamically imported module|Importing a module script failed|Loading chunk/i.test(msg)) {
    window.location.assign(to.fullPath)
  }
})

export default router
