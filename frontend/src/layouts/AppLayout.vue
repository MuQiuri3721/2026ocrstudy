<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  BarChart3,
  BookMarked,
  Clock3,
  FileUp,
  LogOut,
  ShieldCheck,
  Sparkles,
  Wifi,
  WifiOff
} from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import EvalAuditDrawer from '@/components/EvalAuditDrawer.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const auditOpen = ref(false)

const navItems = computed(() => [
  { path: '/dashboard', label: '学情诊断看板', sub: '掌握度与跨次趋势', icon: BarChart3 },
  { path: '/upload', label: '上传与解析', sub: '脱敏矫正 · 8 态队列', icon: FileUp },
  {
    path: auth.demoMode ? '/task/101' : '/task/latest',
    matchPrefix: '/task/',
    label: '试卷归因台',
    sub: '框选校对 · 先修溯源',
    icon: Sparkles
  },
  { path: '/review', label: 'FSRS 今日复习', sub: '艾宾浩斯间隔巩固', icon: Clock3 },
  { path: '/history', label: '历史试卷台账', sub: '重试 · Markdown 导出', icon: BookMarked }
])

const currentPath = computed(() => route.path)

function isActive(item: (typeof navItems.value)[number]): boolean {
  if (item.matchPrefix) return currentPath.value.startsWith(item.matchPrefix)
  return currentPath.value === item.path
}

function toggleMode() {
  auth.setDemoMode(!auth.demoMode)
}

function handleLogout() {
  auth.logout()
  router.push('/login')
}
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar no-print">
      <div class="brand" @click="router.push('/dashboard')">
        <div class="brand-seal">知阅</div>
        <div class="brand-text">
          <div class="brand-name">知阅启思</div>
          <div class="brand-en">ZHIYUE · MATH LAB</div>
        </div>
      </div>

      <nav class="nav-list">
        <div class="nav-group-label">研学闭环</div>
        <router-link
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ active: isActive(item) }"
        >
          <component :is="item.icon" :size="18" class="nav-item__icon" />
          <div class="nav-item__body">
            <div class="nav-item__title">{{ item.label }}</div>
            <div class="nav-item__sub">{{ item.sub }}</div>
          </div>
        </router-link>
      </nav>

      <div class="sidebar-bottom">
        <button type="button" class="audit-pill" @click="auditOpen = true">
          <ShieldCheck :size="14" />
          <span>工程评测与防幻觉审计</span>
        </button>

        <button type="button" class="mode-pill" :class="{ live: !auth.demoMode }" @click="toggleMode">
          <Wifi v-if="!auth.demoMode" :size="14" />
          <WifiOff v-else :size="14" />
          <span>{{ auth.demoMode ? '离线演示模式（可切换联调）' : '实时后端 API（/api）' }}</span>
        </button>

        <div class="user-card">
          <div class="user-avatar">{{ (auth.profile?.nickname || '学').slice(0, 1) }}</div>
          <div class="user-info">
            <div class="user-name">{{ auth.profile?.nickname || '演示学生' }}</div>
            <div class="user-meta">高中数学 · user_id 隔离</div>
          </div>
          <button type="button" class="logout-btn" title="退出登录" @click="handleLogout">
            <LogOut :size="15" />
          </button>
        </div>
      </div>
    </aside>

    <main class="main-canvas">
      <router-view :key="auth.demoMode ? 'demo' : 'live'" />
    </main>

    <EvalAuditDrawer v-model="auditOpen" />
  </div>
</template>

<style scoped>
.app-shell {
  display: flex;
  min-height: 100vh;
  background: var(--bg-canvas);
}

.sidebar {
  width: 248px;
  flex-shrink: 0;
  background: var(--bg-sidebar);
  color: var(--ink-inverse);
  display: flex;
  flex-direction: column;
  padding: 22px 14px 18px;
  position: sticky;
  top: 0;
  height: 100vh;
  border-right: 1px solid rgba(255, 255, 255, 0.06);
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 4px 10px 20px;
  cursor: pointer;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  margin-bottom: 18px;
}

.brand-seal {
  width: 38px;
  height: 38px;
  border-radius: 9px;
  background: var(--vermilion);
  color: #FFFBF7;
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  letter-spacing: 0.05em;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.25);
}

.brand-name {
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: #FFFFFF;
  line-height: 1.2;
}

.brand-en {
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: 0.14em;
  color: rgba(248, 247, 244, 0.5);
  margin-top: 2px;
}

.nav-group-label {
  font-size: 11px;
  letter-spacing: 0.12em;
  color: rgba(248, 247, 244, 0.42);
  padding: 0 12px 8px;
  text-transform: uppercase;
}

.nav-list {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 10px 12px;
  border-radius: 10px;
  text-decoration: none;
  color: rgba(248, 247, 244, 0.72);
  transition: background-color 0.16s ease, color 0.16s ease;
  border: 1px solid transparent;
}

.nav-item:hover {
  background: var(--bg-sidebar-hover);
  color: #FFFFFF;
}

.nav-item.active {
  background: var(--bg-sidebar-active);
  color: #FFFFFF;
  border-color: rgba(255, 255, 255, 0.12);
}

.nav-item__icon {
  flex-shrink: 0;
  opacity: 0.9;
}

.nav-item__title {
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.3;
}

.nav-item__sub {
  font-size: 11px;
  color: rgba(248, 247, 244, 0.45);
  margin-top: 1px;
}

.nav-item.active .nav-item__sub {
  color: rgba(248, 247, 244, 0.7);
}

.sidebar-bottom {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-top: 14px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
}

.audit-pill {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  background: rgba(255, 255, 255, 0.03);
  color: rgba(248, 247, 244, 0.76);
  font-size: 11.5px;
  cursor: pointer;
  transition: all 0.16s ease;
}

.audit-pill:hover {
  background: rgba(255, 255, 255, 0.09);
  color: #FFFFFF;
  border-color: rgba(255, 255, 255, 0.22);
}

.mode-pill {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.05);
  color: rgba(248, 247, 244, 0.85);
  font-size: 11.5px;
  cursor: pointer;
  transition: all 0.16s ease;
}

.mode-pill:hover {
  background: rgba(255, 255, 255, 0.1);
}

.mode-pill.live {
  border-color: rgba(27, 122, 88, 0.65);
  background: rgba(27, 122, 88, 0.22);
  color: #A7F3D0;
}

.user-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.04);
}

.user-avatar {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background: #2C486E;
  color: #FFFFFF;
  font-weight: 700;
  font-size: 13px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.user-info {
  flex: 1;
  min-width: 0;
}

.user-name {
  font-size: 12.5px;
  font-weight: 600;
  color: #FFFFFF;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.user-meta {
  font-size: 11px;
  color: rgba(248, 247, 244, 0.48);
}

.logout-btn {
  border: none;
  background: transparent;
  color: rgba(248, 247, 244, 0.55);
  cursor: pointer;
  padding: 5px;
  border-radius: 6px;
  display: inline-flex;
}

.logout-btn:hover {
  background: rgba(255, 255, 255, 0.1);
  color: #FFFFFF;
}

.main-canvas {
  flex: 1;
  min-width: 0;
  overflow-x: hidden;
}
</style>
