<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import {
  BarChart3,
  BookMarked,
  Brain,
  ChevronDown,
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
import GradualBlur from '@/components/vue-bits/GradualBlur.vue'
import EvalAuditDrawer from '@/components/EvalAuditDrawer.vue'
import SubjectCatalogDrawer from '@/components/SubjectCatalogDrawer.vue'
import CommandPalette from '@/components/CommandPalette.vue'
import FolderNav from '@/components/design/FolderNav.vue'

const route = useRoute()
const isNight = computed(() => route.path.startsWith('/dashboard'))
const router = useRouter()
const auth = useAuthStore()
const subjectStore = useSubjectStore()
const auditOpen = ref(false)
const catalogOpen = ref(false)
const cmdOpen = ref(false)
const moreOpen = ref(false)

/* 顶部菜单收起 / 展开 */
const menuCollapsed = ref(localStorage.getItem('zhiyue_topbar_collapsed') === '1')

function toggleMenu() {
  menuCollapsed.value = !menuCollapsed.value
  localStorage.setItem('zhiyue_topbar_collapsed', menuCollapsed.value ? '1' : '0')
}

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

<<<<<<< HEAD
/* 移动端底部主导航：4 个高频入口 + 更多 */
const mobileTabs = [
  { path: '/dashboard', label: '看板', icon: BarChart3 },
  { path: '/upload', label: '上传', icon: FileUp },
  { path: '/task/latest', matchPrefix: '/task/', label: '归因', icon: Sparkles },
  { path: '/review', label: '复习', icon: Clock3 }
]
=======
const folderNavItems = computed(() =>
  navGroups.value.flatMap((g) => g.items.map((it) => ({ label: it.label, path: it.path })))
)
>>>>>>> fe/main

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
    <header class="topbar no-print" :class="{ 'is-collapsed': menuCollapsed, 'topbar--dark': isNight }">
      <!-- 第一行：品牌 / 搜索 / 状态 / 用户 / 收起按钮 -->
      <div class="topbar__bar">
        <div class="brand" @click="router.push('/dashboard')">
          <div class="brand-seal">知</div>
          <div class="brand-text">
            <div class="brand-name">知阅启思</div>
            <div class="brand-en">研学工作台</div>
          </div>
        </div>

        <button type="button" class="cmd-trigger" @click="cmdOpen = true">
          <Search :size="13" />
          <span class="cmd-trigger__text">快捷搜索与切换...</span>
          <kbd class="cmd-trigger__kbd">Ctrl K</kbd>
        </button>

        <div class="topbar__meta">
          <button type="button" class="catalog-link" @click="catalogOpen = true">
            <Layers :size="11" />{{ subjectStore.packs.length }} 个知识包
          </button>
<<<<<<< HEAD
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
=======
          <el-select
            :model-value="subjectStore.activeSubject"
            size="small"
            class="subject-el-select"
            placeholder="选择学科"
            @update:model-value="(val: string) => subjectStore.setActiveSubject(val)"
>>>>>>> fe/main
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
        </div>

        <div class="topbar__actions">
          <button type="button" class="pill-btn" @click="auditOpen = true">
            <ShieldCheck :size="12" />
            <span>评测审计</span>
          </button>

          <button
            type="button"
            class="pill-btn"
            :class="{ 'pill-btn--live': !auth.demoMode }"
            @click="toggleMode"
          >
            <Wifi v-if="!auth.demoMode" :size="12" />
            <WifiOff v-else :size="12" />
            <span>{{ auth.demoMode ? '离线演示' : '实时后端' }}</span>
            <i class="status-dot" :class="{ live: !auth.demoMode }" />
          </button>

          <div class="user-card">
            <div class="user-avatar">{{ (auth.profile?.nickname || '学').slice(0, 1) }}</div>
            <div class="user-name">{{ auth.profile?.nickname || '演示学生' }}</div>
            <button type="button" class="logout-btn" title="退出登录" @click="handleLogout">
              <LogOut :size="13" />
            </button>
          </div>


        </div>
      </div>

</header>

    <main class="main-canvas" :class="{ 'main-canvas--night': isNight }">
      <router-view :key="`${auth.demoMode ? 'demo' : 'live'}-${subjectStore.activeSubject}`" />
      <div class="canvas-fade" aria-hidden="true">
        <GradualBlur
          position="bottom"
          target="parent"
          height="3.4rem"
          :strength="1.5"
          :layers="4"
          curve="ease-out"
          :z-index="6"
          :tint="isNight ? '#100F12' : '#F7F7F4'"
        />
      </div>
    </main>

<<<<<<< HEAD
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
=======
        <FolderNav :items="folderNavItems" label="菜单" :light="!isNight" />
<EvalAuditDrawer v-model="auditOpen" />
>>>>>>> fe/main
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
  flex-direction: column;
  height: 100vh;
  width: 100%;
  overflow: hidden;
  background-color: var(--bg-canvas);
  background-image: var(--paper-grain);
  background-attachment: fixed;
}

/* ============ 顶部菜单栏 ============ */
.topbar {
  position: relative;
  z-index: 20;
  flex-shrink: 0;
  background: var(--bg-sidebar);
  border-bottom: 1px solid var(--border-hairline);
}

.topbar__bar {
  display: flex;
  align-items: center;
  gap: 14px;
  height: 56px;
  padding: 0 20px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 9px;
  cursor: pointer;
  flex-shrink: 0;
}

/* 朱文印章：替掉“黑方块 + 一个字”，让它像个真物件 */
.brand-seal {
  width: 28px;
  height: 28px;
  border-radius: var(--radius-xs);
  background: var(--vermilion);
  color: #fbf4ed;
  font-family: var(--font-serif);
  font-weight: 700;
  font-size: 15px;
  line-height: 1;
  padding-top: 1px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  box-shadow:
    inset 0 0 0 1px rgba(255, 250, 245, 0.32),
    0 1px 2px rgba(180, 35, 24, 0.24);
  transform: rotate(-3deg);
  transition: transform 0.3s cubic-bezier(0.2, 0.8, 0.2, 1);
}

.brand:hover .brand-seal {
  transform: rotate(0deg);
}

.brand-text {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.brand-name {
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.01em;
  color: var(--ink-primary);
  line-height: 1.15;
}

.brand-en {
  font-size: 10px;
  letter-spacing: 0.04em;
  color: var(--ink-subtle);
}

.cmd-trigger {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 196px;
  padding: 0 10px;
  min-height: 30px;
  border-radius: var(--radius-sm);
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

<<<<<<< HEAD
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
=======
.topbar__meta {
>>>>>>> fe/main
  flex: 1;
  min-width: 0;
  display: flex;
  justify-content: flex-end;
  padding-right: 4px;
}

.topbar__subject {
  font-size: 11.5px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.topbar__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pill-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 27px;
  padding: 0 10px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-muted);
  font-size: 11.5px;
  font-family: var(--font-sans);
  cursor: pointer;
  white-space: nowrap;
  transition: border-color 0.15s ease, color 0.15s ease;
}

.pill-btn:hover {
  border-color: var(--border-strong);
  color: var(--ink-primary);
}

.pill-btn--live {
  color: var(--jade);
  border-color: var(--jade-border);
  background: var(--jade-soft);
}

.status-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--amber);
}

.status-dot.live {
  background: var(--jade);
}

.user-card {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-left: 10px;
  border-left: 1px solid var(--border-hairline);
}

.user-avatar {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--bg-surface-muted);
  color: var(--ink-primary);
  font-family: var(--font-serif);
  font-size: 12px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.user-name {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
  max-width: 96px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.logout-btn {
  width: 24px;
  height: 24px;
  border-radius: 5px;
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

.menu-toggle {
  width: 28px;
  height: 28px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  transition: border-color 0.15s ease, color 0.15s ease;
}

<<<<<<< HEAD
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
=======
.menu-toggle:hover {
  border-color: var(--border-strong);
  color: var(--ink-primary);
}

.menu-toggle svg {
  transition: transform 0.32s cubic-bezier(0.2, 0.8, 0.2, 1);
}

.menu-toggle svg.is-up {
  transform: rotate(180deg);
}

/* 第二行：横向菜单，收起时高度归零 */
.topbar__menu {
  display: flex;
  align-items: center;
  gap: 16px;
  height: 44px;
  padding: 0 20px;
  border-top: 1px solid var(--border-hairline);
  overflow: hidden;
  transition:
    height 0.32s cubic-bezier(0.4, 0, 0.2, 1),
    opacity 0.24s ease;
}

.topbar.is-collapsed .topbar__menu {
  height: 0;
  opacity: 0;
  border-top-color: transparent;
}

.menu-inner {
  display: flex;
  align-items: center;
  gap: 2px;
  flex: 1;
  min-width: 0;
  overflow-x: auto;
  scrollbar-width: none;
}

.menu-inner::-webkit-scrollbar {
  display: none;
}

.menu-group {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding-right: 8px;
  font-size: 10.5px;
  letter-spacing: 0.06em;
  color: var(--ink-subtle);
  white-space: nowrap;
}

.menu-group::before {
  content: '';
  width: 4px;
  height: 4px;
  background: var(--vermilion);
  flex-shrink: 0;
}

.menu-group--sep {
  margin-left: 10px;
  padding-left: 13px;
  border-left: 1px solid var(--border-hairline);
}

.menu-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 11px;
  border-radius: var(--radius-sm);
  color: var(--ink-secondary);
  font-size: 12.5px;
  font-weight: 500;
  text-decoration: none;
  white-space: nowrap;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.menu-item:hover {
  background: var(--bg-sidebar-hover);
  color: var(--ink-primary);
}

.menu-item.active {
  background: var(--ink-primary);
  color: var(--ink-inverse);
}

.menu-item__icon {
  color: var(--ink-muted);
  flex-shrink: 0;
}

.menu-item.active .menu-item__icon {
  color: var(--ink-inverse);
}

.subject-switcher {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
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
  white-space: nowrap;
}

.catalog-link:hover {
  color: var(--ink-primary);
  text-decoration: underline;
}

.subject-el-select {
  width: 186px;
}

/* ============ 画布 ============ */
.main-canvas.main-canvas--night {
  background-color: #0a0910 !important;
  background-image: none !important;
}

.main-canvas {
  flex: 1;
  min-height: 0;
  min-width: 0;
  overflow-y: auto;
  /* 让 KaTeX 的 MathML 无障碍层等绝对定位节点被收进滚动容器，
     否则它们会撑高 <html>，滚轮一动整页就露出白底 */
  position: relative;
  background: transparent;
}

/* 画布底边渐进模糊：内容滑出视口前先化进纸里 */
.canvas-fade {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  height: 0;
  z-index: 6;
  pointer-events: none;
}

@media (max-width: 1180px) {
  .cmd-trigger {
    width: 150px;
>>>>>>> fe/main
  }
  .topbar__subject {
    display: none;
  }
  .subject-el-select {
    width: 156px;
  }
}

@media (max-width: 980px) {
  .brand-text,
  .catalog-link {
    display: none;
  }
  .pill-btn span {
    display: none;
  }
  .pill-btn {
    padding: 0 8px;
  }
  .topbar__bar {
    gap: 10px;
    padding: 0 14px;
  }
  .topbar__menu {
    padding: 0 14px;
  }
  .user-name {
    display: none;
  }
}

/* 顶栏第一行：知识包 + 学科选择器 */
.topbar__meta {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.topbar__meta .subject-el-select {
  width: 196px;
}

.topbar {
  flex-wrap: nowrap;
}

/* ===== 看板页：顶栏转深色，与夜空接上 ===== */
.topbar--dark {
  background: rgba(10, 9, 16, 0.9);
  border-bottom-color: rgba(243, 239, 230, 0.1);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
}

.topbar--dark .brand-name {
  color: var(--nv-paper, #f3efe6);
}

.topbar--dark .brand-en {
  color: rgba(243, 239, 230, 0.45);
}

.topbar--dark .cmd-trigger {
  background: rgba(243, 239, 230, 0.06);
  border-color: rgba(243, 239, 230, 0.12);
  color: rgba(243, 239, 230, 0.62);
}

.topbar--dark .cmd-trigger:hover {
  background: rgba(243, 239, 230, 0.1);
  color: rgba(243, 239, 230, 0.9);
}

.topbar--dark .cmd-trigger__kbd {
  border-color: rgba(243, 239, 230, 0.16);
  color: rgba(243, 239, 230, 0.5);
}

.topbar--dark .catalog-link {
  color: rgba(243, 239, 230, 0.62);
}

.topbar--dark .pill-btn {
  background: rgba(243, 239, 230, 0.05);
  border-color: rgba(243, 239, 230, 0.12);
  color: rgba(243, 239, 230, 0.72);
}

.topbar--dark .pill-btn:hover {
  border-color: rgba(243, 239, 230, 0.24);
  color: #f3efe6;
}

.topbar--dark .user-card {
  border-left-color: rgba(243, 239, 230, 0.12);
  color: #f3efe6;
}

.topbar--dark .user-card__meta {
  color: rgba(243, 239, 230, 0.45);
}

.topbar--dark :deep(.subject-el-select .el-select__wrapper) {
  background: rgba(243, 239, 230, 0.06);
  box-shadow: inset 0 0 0 1px rgba(243, 239, 230, 0.12);
}

.topbar--dark :deep(.subject-el-select .el-select__placeholder),
.topbar--dark :deep(.subject-el-select .el-select__selected-item) {
  color: rgba(243, 239, 230, 0.78);
}

.topbar--dark :deep(.subject-el-select .el-select__wrapper) {
  background-color: rgba(243, 239, 230, 0.06) !important;
  box-shadow: inset 0 0 0 1px rgba(243, 239, 230, 0.14) !important;
}

.topbar--dark :deep(.subject-el-select .el-select__placeholder),
.topbar--dark :deep(.subject-el-select .el-select__placeholder span),
.topbar--dark :deep(.subject-el-select .el-select__selected-item) {
  color: rgba(243, 239, 230, 0.82) !important;
}

.topbar--dark :deep(.subject-el-select .el-select__caret) {
  color: rgba(243, 239, 230, 0.5) !important;
}

.topbar--dark :deep(.subject-el-select:hover .el-select__wrapper) {
  box-shadow: inset 0 0 0 1px rgba(243, 239, 230, 0.26) !important;
}

.topbar--dark .user-card__name {
  color: #f3efe6;
}

.topbar--dark .cmd-trigger__kbd {
  background: rgba(243, 239, 230, 0.08);
  border-color: rgba(243, 239, 230, 0.14);
  color: rgba(243, 239, 230, 0.55);
}
</style>
