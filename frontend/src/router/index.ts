import { createRouter, createWebHistory } from 'vue-router'
import AppLayout from '@/layouts/AppLayout.vue'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/login/LoginView.vue'),
      meta: { public: true }
    },
    {
      path: '/report/:taskId',
      name: 'report',
      component: () => import('@/views/report/ReportView.vue')
    },
    {
      path: '/',
      component: AppLayout,
      redirect: '/dashboard',
      children: [
        { path: 'dashboard', name: 'dashboard', component: () => import('@/views/dashboard/DashboardView.vue') },
        { path: 'chat', name: 'chat', component: () => import('@/views/chat/ChatView.vue') },
        { path: 'upload', name: 'upload', component: () => import('@/views/upload/UploadView.vue') },
        { path: 'task/:id', name: 'task-detail', component: () => import('@/views/task/TaskDetailView.vue') },
        { path: 'review', name: 'review', component: () => import('@/views/review/ReviewView.vue') },
        { path: 'history', name: 'history', component: () => import('@/views/history/HistoryView.vue') },
        { path: 'profile', name: 'profile', component: () => import('@/views/profile/ProfileView.vue') },
        { path: 'knowledge', name: 'knowledge', component: () => import('@/views/knowledge/KnowledgeView.vue') }
      ]
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/views/error/NotFoundView.vue'),
      meta: { public: true }
    }
  ]
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (!to.meta.public && !auth.isAuthenticated) {
    return '/login'
  }
  return true
})

// 生产环境重新构建后若旧标签页请求到已过期的懒加载 chunk，自动平滑刷新加载新包
router.onError((err, to) => {
  const msg = String(err?.message || err || '')
  if (/Failed to fetch dynamically imported module|Importing a module script failed|Loading chunk/i.test(msg)) {
    window.location.assign(to.fullPath)
  }
})

export default router
