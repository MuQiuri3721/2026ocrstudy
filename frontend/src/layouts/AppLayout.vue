<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import {
  BarChart3,
  BookMarked,
  Brain,
  Clock3,
  FileUp,
  Layers,
  LogOut,
  MessageSquare,
  MoreHorizontal,
  Network,
  Search,
  ShieldCheck,
  Sparkles,
  Wifi,
  WifiOff
} from 'lucide-vue-next'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useSubjectStore } from '@/stores/subject'
import EvalAuditDrawer from '@/components/EvalAuditDrawer.vue'
import SubjectCatalogDrawer from '@/components/SubjectCatalogDrawer.vue'
import CommandPalette from '@/components/CommandPalette.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const subjectStore = useSubjectStore()
const auditOpen = ref(false)
const catalogOpen = ref(false)
const cmdOpen = ref(false)
const moreOpen = ref(false)

const navGroups = computed(() => [
  {
    label: '研学',
    items: [
      { path: '/dashboard', label: '学情诊断看板', icon: BarChart3 },
      { path: '/chat', label: 'AI 学科对话', icon: MessageSquare },
      { path: '/upload', label: '上传与解析', icon: FileUp },
      { path: '/task/latest', matchPrefix: '/task/', label: '试卷归因台', icon: Sparkles },
      { path: '/review', label: 'FSRS 今日复习', icon: Clock3 }
    ]
  },
  {
    label: '档案',
    items: [
      { path: '/history', label: '历史试卷台账', icon: BookMarked },
      { path: '/profile', label: '个人认知画像', icon: Brain },
      { path: '/knowledge', label: '双链知识库', icon: Network }
    ]
  }
])

const currentPath = computed(() => route.path)

/* 移动端底部主导航：4 个高频入口 + 更多 */
const mobileTabs = [
  { path: '/dashboard', label: '看板', icon: BarChart3 },
  { path: '/upload', label: '上传', icon: FileUp },
  { path: '/task/latest', matchPrefix: '/task/', label: '归因', icon: Sparkles },
  { path: '/review', label: '复习', icon: Clock3 }
]

function isActive(item: { path: string; matchPrefix?: string }): boolean {
  if (item.matchPrefix) return currentPath.value.startsWith(item.matchPrefix)
  return currentPath.value === item.path
}

function toggleMode() {
  if (auth.demoMode) {
    if (auth.token && auth.token !== 'demo-jwt-zhiyue-2026') {
      auth.setDemoMode(false)
      toast.info('已切换至实时后端 API (/api)')
      return
    }
    auth.logout()
    router.push('/login')
    toast.info('实时模式需要登录：demo / demo1234')
    return
  }
  auth.setDemoMode(true)
  toast.info('已切换至离线完整演示模式')
}

function handleLogout() {
  auth.logout()
  router.push('/login')
}

const allNavItems = computed(() => navGroups.value.flatMap((group) => group.items))

function goMobile(path: string) {
  moreOpen.value = false
  router.push(path)
}

function openAudit() {
  moreOpen.value = false
  auditOpen.value = true
}

function switchMode() {
  moreOpen.value = false
  toggleMode()
}

async function syncSubjects() {
  try {
    const list = await api.listSubjects()
    subjectStore.setPacks(list)
  } catch {
    // 后端不可达或未登录时保留本地缓存/内置清单，避免下拉退回 7 个兜底包
  }
}

onMounted(syncSubjects)
watch(() => auth.demoMode, syncSubjects)
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar no-print">
      <div class="brand" @click="router.push('/dashboard')">
        <div class="brand-seal">知</div>
        <div class="brand-text">
          <div class="brand-name">知阅启思</div>
          <div class="brand-en">研学工作台</div>
        </div>
      </div>

      <!-- Ctrl+K 快捷命令入口 -->
      <button type="button" class="cmd-trigger" @click="cmdOpen = true">
        <Search :size="13" />
        <span class="cmd-trigger__text">快捷搜索与切换...</span>
        <kbd class="cmd-trigger__kbd">Ctrl K</kbd>
      </button>

      <!-- 多学段 × 多学科切换器（使用现代 Element Select 替代原生 select） -->
      <div class="subject-switcher">
        <div class="switcher-head">
          <span class="switcher-label">学科视角</span>
          <button type="button" class="catalog-link" @click="catalogOpen = true">
            <Layers :size="11" />{{ subjectStore.packs.length }} 个知识包
          </button>
          <button v-if="auth.demoMode" type="button" class="demo-chip" @click="toggleMode">演示数据 · 切实时</button>
        </div>
        <el-select
          :model-value="subjectStore.activeSubject"
          size="small"
          class="subject-el-select"
          placeholder="选择学科"
          @update:model-value="(val: string) => subjectStore.setActiveSubject(val)"
        >
          <el-option value="all" label="全学段 · 多学科聚合" />
          <el-option-group v-for="[stage, items] in subjectStore.groupedPacks" :key="stage" :label="stage">
            <el-option
              v-for="pack in items"
              :key="pack.code"
              :value="pack.code"
              :label="`${pack.name} (${pack.kpCount}点)`"
            />
          </el-option-group>
        </el-select>
        <div v-if="auth.demoMode" class="demo-hint">离线演示含 7 个完整示范包 · 24 学科全量请登录实时后端</div>
      </div>

      <nav class="nav-list">
        <template v-for="(group, gi) in navGroups" :key="group.label">
          <div class="nav-group-label" :class="{ 'nav-group-label--sep': gi > 0 }">{{ group.label }}</div>
          <router-link
            v-for="item in group.items"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ active: isActive(item) }"
          >
            <component :is="item.icon" :size="16" class="nav-item__icon" />
            <span class="nav-item__title">{{ item.label }}</span>
          </router-link>
        </template>
      </nav>

      <div class="sidebar-bottom">
        <button type="button" class="side-action" @click="auditOpen = true">
          <ShieldCheck :size="14" class="side-action__icon" />
          <span>评测与防幻觉审计</span>
        </button>

        <button type="button" class="side-action" :class="{ 'side-action--live': !auth.demoMode }" @click="toggleMode">
          <Wifi v-if="!auth.demoMode" :size="14" class="side-action__icon" />
          <WifiOff v-else :size="14" class="side-action__icon" />
          <span>{{ auth.demoMode ? '离线演示模式' : '实时后端 (/api)' }}</span>
          <span class="status-dot" :class="{ live: !auth.demoMode }" />
        </button>

        <div class="user-card">
          <div class="user-avatar">{{ (auth.profile?.nickname || '学').slice(0, 1) }}</div>
          <div class="user-info">
            <div class="user-name">{{ auth.profile?.nickname || '演示学生' }}</div>
            <div class="user-meta">{{ subjectStore.activeLabel }}</div>
          </div>
          <button type="button" class="logout-btn" title="退出登录" @click="handleLogout">
            <LogOut :size="14" />
          </button>
        </div>
      </div>
    </aside>

    <main class="main-canvas">
      <router-view :key="`${auth.demoMode ? 'demo' : 'live'}-${subjectStore.activeSubject}`" />
    </main>

    <!-- 移动端底部主导航 -->
    <nav class="mobile-tabbar no-print">
      <router-link
        v-for="tab in mobileTabs"
        :key="tab.path"
        :to="tab.path"
        class="tabbar-item"
        :class="{ active: isActive(tab) }"
      >
        <component :is="tab.icon" :size="20" />
        <span>{{ tab.label }}</span>
      </router-link>
      <button type="button" class="tabbar-item" :class="{ active: moreOpen }" @click="moreOpen = true">
        <MoreHorizontal :size="20" />
        <span>更多</span>
      </button>
    </nav>

    <!-- 移动端更多面板 -->
    <el-drawer v-model="moreOpen" direction="btt" size="56%" :with-header="false" class="mobile-more">
      <div class="more-sheet">
        <div class="more-sheet__handle" />
        <div class="more-grid">
          <button
            v-for="item in allNavItems"
            :key="item.path"
            type="button"
            class="more-item"
            :class="{ active: isActive(item) }"
            @click="goMobile(item.path)"
          >
            <component :is="item.icon" :size="18" />
            <span>{{ item.label }}</span>
          </button>
        </div>
        <div class="more-actions">
          <button type="button" class="more-action" @click="openAudit">
            <ShieldCheck :size="16" />评测与防幻觉审计
          </button>
          <button type="button" class="more-action" @click="switchMode">
            <Wifi v-if="!auth.demoMode" :size="16" />
            <WifiOff v-else :size="16" />
            {{ auth.demoMode ? '离线演示模式' : '实时后端 (/api)' }}
          </button>
          <button type="button" class="more-action" @click="handleLogout">
            <LogOut :size="16" />退出登录
          </button>
        </div>
      </div>
    </el-drawer>

    <EvalAuditDrawer v-model="auditOpen" />
    <SubjectCatalogDrawer v-model="catalogOpen" />
    <CommandPalette
      v-model="cmdOpen"
      @open-audit="auditOpen = true"
      @open-catalog="catalogOpen = true"
    />
  </div>
</template>

<style scoped>
.app-shell {
  display: flex;
  height: 100vh;
  width: 100%;
  overflow: hidden;
  background: var(--bg-canvas);
}

.sidebar {
  width: 240px;
  flex-shrink: 0;
  background: var(--bg-sidebar);
  border-right: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  padding: 20px 14px 16px;
  gap: 14px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 4px;
  cursor: pointer;
}

.brand-seal {
  width: 28px;
  height: 28px;
  border-radius: 7px;
  background: var(--ink-primary);
  color: var(--ink-inverse);
  font-family: var(--font-serif);
  font-weight: 600;
  font-size: 15px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.brand-name {
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 600;
  letter-spacing: 0.01em;
  color: var(--ink-primary);
  line-height: 1.2;
}

.brand-en {
  font-size: 10.5px;
  font-weight: 500;
  letter-spacing: 0.02em;
  color: var(--ink-subtle);
  margin-top: 1px;
}

.cmd-trigger {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  padding: 0 11px;
  min-height: 32px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-muted);
  font-size: 12px;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease, background-color 0.15s ease;
}

.cmd-trigger:hover {
  border-color: var(--border-strong);
  background: var(--bg-surface-muted);
  color: var(--ink-primary);
}

.cmd-trigger__text {
  flex: 1;
  text-align: left;
}

.cmd-trigger__kbd {
  font-family: var(--font-mono);
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-hairline);
  color: var(--ink-muted);
}

/* 学科切换：去掉卡片外壳，只留一条细分隔线 */
.subject-switcher {
  padding: 0 4px 13px;
  border-bottom: 1px solid var(--border-hairline);
}

.switcher-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 7px;
}

.switcher-label {
  font-size: 11px;
  font-weight: 500;
  color: var(--ink-subtle);
}

.catalog-link {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  border: none;
  background: transparent;
  color: var(--ink-muted);
  font-size: 11px;
  font-weight: 500;
  cursor: pointer;
  padding: 0;
}

.demo-chip {
  margin-left: auto;
  border: 1px solid rgba(201, 122, 58, 0.35);
  background: rgba(201, 122, 58, 0.08);
  color: #a45a1f;
  font-size: 10px;
  line-height: 1.4;
  padding: 1px 6px;
  border-radius: 999px;
  cursor: pointer;
  white-space: nowrap;
}

.demo-chip:hover {
  background: rgba(201, 122, 58, 0.16);
}

.catalog-link:hover {
  color: var(--ink-primary);
  text-decoration: underline;
}

.subject-el-select {
  width: 100%;
}

.demo-hint {
  margin-top: 7px;
  font-size: 10.5px;
  line-height: 1.5;
  color: var(--ink-subtle);
}

.nav-list {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 1px;
  overflow-y: auto;
}

.nav-group-label {
  font-size: 11px;
  font-weight: 500;
  color: var(--ink-subtle);
  padding: 0 12px 6px;
  margin-top: 12px;
}

.nav-group-label:first-child {
  margin-top: 0;
}

.nav-group-label--sep {
  padding-top: 12px;
  border-top: 1px solid var(--border-hairline);
  margin-top: 14px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 8px 12px;
  border-radius: 999px;
  text-decoration: none;
  color: var(--ink-secondary);
  font-size: 13.5px;
  font-weight: 500;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.nav-item:hover {
  background: var(--bg-sidebar-hover);
  color: var(--ink-primary);
}

.nav-item.active {
  background: var(--ink-primary);
  color: var(--ink-inverse);
  font-weight: 500;
}

.nav-item.active:hover {
  background: var(--ink-primary);
  color: var(--ink-inverse);
}

.nav-item__icon {
  color: var(--ink-muted);
  flex-shrink: 0;
}

.nav-item.active .nav-item__icon {
  color: var(--ink-inverse);
}

.sidebar-bottom {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding-top: 12px;
  border-top: 1px solid var(--border-hairline);
}

.side-action {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 7px 12px;
  border-radius: 999px;
  border: none;
  background: transparent;
  color: var(--ink-secondary);
  font-size: 12.5px;
  font-weight: 500;
  font-family: var(--font-sans);
  cursor: pointer;
  text-align: left;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.side-action:hover {
  background: var(--bg-sidebar-hover);
  color: var(--ink-primary);
}

.side-action__icon {
  color: var(--ink-muted);
  flex-shrink: 0;
}

.side-action--live {
  color: var(--jade);
}

.side-action--live .side-action__icon {
  color: var(--jade);
}

.status-dot {
  margin-left: auto;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--amber);
}

.status-dot.live {
  background: var(--jade);
}

.user-card {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 10px 4px 0;
  margin-top: 4px;
  border-top: 1px solid var(--border-hairline);
}

.user-avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--bg-surface-muted);
  color: var(--ink-primary);
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 600;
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
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.user-meta {
  font-size: 11px;
  color: var(--ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.logout-btn {
  width: 26px;
  height: 26px;
  border-radius: 6px;
  border: none;
  background: transparent;
  color: var(--ink-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.logout-btn:hover {
  background: var(--vermilion-soft);
  color: var(--vermilion);
}

.main-canvas {
  flex: 1;
  min-width: 0;
  height: 100vh;
  overflow-y: auto;
  background: var(--bg-canvas);
}

/* ============ 移动端（≤768px）============ */
.mobile-tabbar {
  display: none;
}

:global(.mobile-more .el-drawer) {
  border-radius: 22px 22px 0 0 !important;
  border: none !important;
}

:global(.more-sheet) {
  padding: 0 6px 10px;
}

:global(.more-sheet__handle) {
  width: 38px;
  height: 4px;
  border-radius: 99px;
  background: var(--border-strong);
  margin: 0 auto 16px;
}

:global(.more-grid) {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

:global(.more-item) {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 14px 6px;
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  background: var(--bg-surface);
  color: var(--ink-secondary);
  font-size: 12px;
  font-family: var(--font-sans);
  cursor: pointer;
}

:global(.more-item.active) {
  background: var(--ink-primary);
  border-color: var(--ink-primary);
  color: var(--ink-inverse);
}

:global(.more-actions) {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--border-hairline);
}

:global(.more-action) {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 11px 12px;
  border: none;
  border-radius: 12px;
  background: transparent;
  color: var(--ink-secondary);
  font-size: 13px;
  font-family: var(--font-sans);
  cursor: pointer;
  text-align: left;
}

:global(.more-action:active) {
  background: var(--bg-surface-muted);
}

@media (max-width: 768px) {
  .app-shell {
    display: block;
  }
  .sidebar {
    position: sticky;
    top: 0;
    z-index: 20;
    width: 100%;
    padding: 10px 12px 8px;
    gap: 8px;
    background: var(--bg-sidebar);
    border-right: none;
    border-bottom: 1px solid var(--border-hairline);
  }
  .brand {
    padding: 0 2px;
  }
  .brand-name {
    font-size: 15px;
  }
  .subject-switcher {
    padding: 0 0 4px;
    border-bottom: none;
  }
  .switcher-head {
    margin-bottom: 4px;
  }
  .nav-list,
  .sidebar-bottom,
  .cmd-trigger {
    display: none;
  }
  .main-canvas {
    height: auto;
    min-height: 0;
    overflow: visible;
    padding-bottom: calc(68px + env(safe-area-inset-bottom));
  }
  .mobile-tabbar {
    display: flex;
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 40;
    background: rgba(255, 255, 255, 0.94);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border-top: 1px solid var(--border-hairline);
    padding: 6px 6px calc(6px + env(safe-area-inset-bottom));
  }
  .tabbar-item {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    padding: 6px 0;
    border: none;
    border-radius: 12px;
    background: transparent;
    color: var(--ink-muted);
    font-size: 10.5px;
    font-family: var(--font-sans);
    text-decoration: none;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  .tabbar-item.active {
    color: var(--ink-primary);
    font-weight: 600;
  }
}

@media (max-width: 900px) {
  .app-shell {
    flex-direction: column;
    height: auto;
    min-height: 100vh;
    overflow: visible;
  }
  .sidebar {
    width: 100%;
    height: auto;
    padding: 12px 14px 10px;
    gap: 10px;
    border-right: none;
    border-bottom: 1px solid var(--border-hairline);
  }
  .brand-seal {
    width: 24px;
    height: 24px;
    font-size: 13px;
    border-radius: 6px;
  }
  .brand-name {
    font-size: 15px;
  }
  .brand-en,
  .cmd-trigger,
  .nav-group-label,
  .demo-hint {
    display: none;
  }
  .subject-switcher {
    padding: 0 0 8px;
  }
  .nav-list {
    flex-direction: row;
    overflow-x: auto;
    gap: 4px;
    padding-bottom: 2px;
  }
  .nav-item {
    flex-shrink: 0;
    white-space: nowrap;
    padding: 7px 11px;
    font-size: 12.5px;
  }
  .nav-item__icon {
    width: 14px;
    height: 14px;
  }
  .sidebar-bottom {
    flex-direction: row;
    align-items: center;
    gap: 6px;
    padding-top: 8px;
    overflow-x: auto;
  }
  .side-action {
    width: auto;
    flex-shrink: 0;
    white-space: nowrap;
    padding: 6px 10px;
    font-size: 11.5px;
  }
  .user-card {
    flex-shrink: 0;
    margin-top: 0;
    padding: 0 0 0 4px;
    border-top: none;
  }
  .user-info {
    display: none;
  }
  .main-canvas {
    height: auto;
    min-height: 0;
    overflow: visible;
  }
}
</style>
