<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import {
  BarChart3,
  BookMarked,
  Brain,
  Clock3,
  FileUp,
  Home,
  Layers,
  LogOut,
  MessageSquare,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  Search,
  ShieldCheck,
  Sparkles,
  Wifi,
  WifiOff
} from 'lucide-vue-next'
import { api } from '@/api/client'
import { releaseViewport, useViewport } from '@/composables/useViewport'
import { detectRenderBackend, renderBackendLabel } from '@/utils/renderBackend'
import UpdateNotice from '@/components/UpdateNotice.vue'
import { useAuthStore } from '@/stores/auth'
import { useSubjectStore } from '@/stores/subject'

const EvalAuditDrawer = defineAsyncComponent(() => import('@/components/EvalAuditDrawer.vue'))
const SubjectCatalogDrawer = defineAsyncComponent(() => import('@/components/SubjectCatalogDrawer.vue'))
const CommandPalette = defineAsyncComponent(() => import('@/components/CommandPalette.vue'))
const MobileTabBar = defineAsyncComponent(() => import('@/components/mobile/MobileTabBar.vue'))
const MobileMoreSheet = defineAsyncComponent(() => import('@/components/mobile/MobileMoreSheet.vue'))

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const subjectStore = useSubjectStore()
const auditOpen = ref(false)
const catalogOpen = ref(false)
const cmdOpen = ref(false)
const moreSheetOpen = ref(false)
const collapsed = ref(false)
/* 多端适配：全型号手机 + 横屏手机（isMobile）走底部 5 槽 TabBar，平板（641px–1024px）统一收成左侧图标条 */
const { isMobile, isTablet, isOnline } = useViewport()
const drawerOpen = ref(false)
let scrollIdleTimer: number | null = null

/* 渲染后端提示：仅当浏览器退回软件渲染（GPU 加速未开启 / 跑在核显 / 远程虚拟显示器）时出现。
   硬件加速正常时不渲染任何提示条，因此不影响现有界面。 */
const HINT_KEY = 'zhiyue_render_hint_dismissed_v1'
const softwareRender = ref(false)
const hintDismissed = ref(false)
try {
  hintDismissed.value = localStorage.getItem(HINT_KEY) === '1'
} catch {
  hintDismissed.value = false
}
onMounted(() => {
  softwareRender.value = detectRenderBackend() === 'software'
})
function dismissRenderHint() {
  hintDismissed.value = true
  try {
    localStorage.setItem(HINT_KEY, '1')
  } catch {
    /* 忽略隐私模式下的写入失败 */
  }
}

/* 路由切换后复位主画布的滚动位置。
   本应用的滚动容器是布局里的 <main class="main-canvas">（overflow-y:auto），
   **不是 window** —— 浏览器的原生复位与 vue-router 的 scrollBehavior 都只作用于
   window，够不到这个自定义容器，于是切页后滚动位置会被上一页「带过去」：
     · 切到短页面 → 直接停在底部，滚轮怎么划都不动（体感就是「划不动」）
     · 切到长页面 → 停在上一页的深度，页面顶部整块看不见
   这里按「切页回顶部」复位；因为路由组件是异步 chunk + KeepAlive，
   可视高度要等内容真正挂载后才确定，所以在 nextTick 与两帧 rAF 后各补一次。 */
function resetCanvasScroll() {
  const canvas = document.getElementById('main-content')
  if (canvas && canvas.scrollTop !== 0) canvas.scrollTop = 0
}

function scheduleCanvasScrollReset() {
  resetCanvasScroll()
  nextTick(() => {
    resetCanvasScroll()
    requestAnimationFrame(() => {
      resetCanvasScroll()
      requestAnimationFrame(resetCanvasScroll)
    })
  })
}

/* 路由切换后收起移动端抽屉，避免遮住新页面；同时复位主画布滚动位置 */
watch(
  () => route.path,
  () => {
    drawerOpen.value = false
    moreSheetOpen.value = false
    scheduleCanvasScrollReset()
  }
)

/* 抽屉打开时锁住背景滚动，避免手指在遮罩上滑动时页面跟着滚 */
watch(drawerOpen, (open) => {
  document.body.style.overflow = open ? 'hidden' : ''
})

/* 转屏或拉宽到非手机宽度时收起抽屉，否则会留下一个空的遮罩 */
watch(isMobile, (mobile) => {
  if (!mobile) {
    drawerOpen.value = false
    moreSheetOpen.value = false
  }
})

/* 进入平板宽度自动收起侧栏；退回桌面宽度恢复展开 */
watch(
  isTablet,
  (narrow) => {
    if (narrow) collapsed.value = true
    else if (!isMobile.value) collapsed.value = false
  },
  { immediate: true }
)

/* 首次进入某页时先画一帧骨架，再把页面组件挂上去：
   点导航立刻有反馈，不会出现"点完没反应"；已访问过的页面走 KeepAlive，不闪骨架。 */
const routeSkeleton = ref(false)
const visitedRoutes = new Set<string>()
let skeletonRaf = 0

watch(
  () => route.path,
  (path) => {
    if (!path || visitedRoutes.has(path)) return
    routeSkeleton.value = true
    if (skeletonRaf) cancelAnimationFrame(skeletonRaf)
    skeletonRaf = requestAnimationFrame(() => {
      skeletonRaf = requestAnimationFrame(() => {
        skeletonRaf = 0
        routeSkeleton.value = false
        visitedRoutes.add(path)
        // 骨架屏撤下、内容真正挂载后再复位一次（此时容器高度才是最终值）
        resetCanvasScroll()
      })
    })
  }
)

/* 动效全部保留，只是把"滚动中 / 切到后台"这两个不该抢帧的时刻告诉样式层，
   由 CSS 暂停播放（animation-play-state: paused），停滚 160ms 后自动恢复。 */
function markScrolling() {
  const root = document.documentElement
  if (!root.classList.contains('is-scrolling')) root.classList.add('is-scrolling')
  if (scrollIdleTimer) window.clearTimeout(scrollIdleTimer)
  scrollIdleTimer = window.setTimeout(() => root.classList.remove('is-scrolling'), 160)
}

function syncVisibility() {
  document.documentElement.classList.toggle('is-tab-hidden', document.hidden)
}

function onCanvasScroll() {
  markScrolling()
}

/* 主画布之外的「滚动死区」兜底。
   主画布的滚动链只包含它自己：左侧栏、画布 8px 外边距、圆角外的空白都不在链上
   （body 是 100% 高且不滚），滚轮落在这些位置时页面完全不动——实测鼠标停在侧栏上
   滚轮时 main-canvas 的 scrollTop 一次都不变。
   侧栏导航（.nav-scroll）这类自身可滚的区域，滚到边界后同样断链（父级是 overflow:hidden），
   继续滚也不会带动页面，鼠标停在哪就决定能不能滚，体感就是「时好时坏」。
   这里统一兜底：目标不在主画布内、且沿途所有可滚容器都已到边界时，把滚动转给主画布。 */
function hasUnfinishedScroller(el: HTMLElement, deltaY: number): boolean {
  let cur: HTMLElement | null = el
  while (cur && cur !== document.body) {
    const style = window.getComputedStyle(cur)
    if (/(auto|scroll)/.test(style.overflowY) && cur.scrollHeight > cur.clientHeight + 1) {
      if (deltaY > 0 && cur.scrollTop + cur.clientHeight < cur.scrollHeight - 1) return true
      if (deltaY < 0 && cur.scrollTop > 0) return true
    }
    cur = cur.parentElement
  }
  return false
}

/* 关闭的 Element Plus 对话框会把 .el-overlay 留在 DOM 里（display:none），
   必须按可见性判断，否则会把所有兜底转发全部挡掉。 */
function hasVisibleOverlay(): boolean {
  const nodes = document.querySelectorAll<HTMLElement>('.cmd-backdrop, .el-overlay')
  for (const node of nodes) {
    const style = window.getComputedStyle(node)
    if (style.display !== 'none' && style.visibility !== 'hidden') return true
  }
  return false
}

function onShellWheel(e: WheelEvent) {
  const target = e.target instanceof HTMLElement ? e.target : null
  const canvas = document.getElementById('main-content')
  if (!target || !canvas || !e.deltaY) return
  // 主画布内交给原生滚动链（内部面板到边界后会自动带动画布）
  if (canvas.contains(target)) return
  if (document.body.style.overflow === 'hidden') return
  if (document.body.classList.contains('el-popup-parent--hidden')) return
  // 全局弹层（命令面板 / Element Plus 遮罩）打开时不接管
  if (hasVisibleOverlay()) return
  // 表单控件上的滚轮可能是调节数值，保持原生行为
  if (target.closest('input, textarea, select, [role="slider"], .el-input-number, .el-slider')) return
  // 沿途还有没滚到头的容器：让浏览器原生滚它
  if (hasUnfinishedScroller(target, e.deltaY)) return
  if (canvas.scrollHeight <= canvas.clientHeight + 1) return
  canvas.scrollTop += e.deltaMode === 1 ? e.deltaY * 16 : e.deltaY
}

function handleGlobalShortcut(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    cmdOpen.value = !cmdOpen.value
  }
}

/* 首屏稳定后空闲预取其他工作台页面的路由 chunk：
   把"下载 + 解析"从点击那一刻挪到空闲时间，点导航时只剩组件挂载，
   纯加载层优化，不改变任何视觉与交互。 */
const ROUTE_PREFETCH: Array<() => Promise<unknown>> = [
  () => import('@/views/knowledge/KnowledgeView.vue'),
  () => import('@/views/review/ReviewView.vue'),
  () => import('@/views/history/HistoryView.vue'),
  () => import('@/views/profile/ProfileView.vue'),
  () => import('@/views/dashboard/DashboardView.vue'),
  () => import('@/views/upload/UploadView.vue'),
  // ChatView 是单路由里最大的一个 chunk（约 205KB，还带全屏字符画引擎），
  // 漏掉它会让「第一次点进 AI 对话」明显比其它页面慢一拍。
  () => import('@/views/chat/ChatView.vue')
]

function scheduleRoutePrefetch() {
  type IdleCb = (cb: () => void, opt?: { timeout: number }) => number
  const idle = (window as unknown as { requestIdleCallback?: IdleCb }).requestIdleCallback
  const run = () => {
    // 并行预取：空闲期把 chunk 下载并求值完，点导航时只剩组件挂载
    for (const load of ROUTE_PREFETCH) void load().catch(() => undefined)
  }
  if (idle) idle(run, { timeout: 2500 })
  else window.setTimeout(run, 800)
}

onMounted(() => {
  visitedRoutes.add(route.path)
  window.addEventListener('keydown', handleGlobalShortcut)
  document.addEventListener('visibilitychange', syncVisibility)
  // 挂在 document 上：滚轮落在 Teleport 到 body 的浮层（提示、toast 等）里也能兜底
  document.addEventListener('wheel', onShellWheel, { passive: true })
  syncVisibility()
  scheduleRoutePrefetch()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleGlobalShortcut)
  document.removeEventListener('visibilitychange', syncVisibility)
  document.removeEventListener('wheel', onShellWheel)
  if (scrollIdleTimer) window.clearTimeout(scrollIdleTimer)
  if (skeletonRaf) cancelAnimationFrame(skeletonRaf)
  document.documentElement.classList.remove('is-scrolling', 'is-tab-hidden')
  releaseViewport()
})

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

/* 移动端顶栏显示当前页标题：按路由在导航项里找匹配项 */
const currentTitle = computed(() => {
  const path = route.path
  const items = navGroups.value.flatMap((group) => group.items) as Array<{
    path: string
    label: string
    matchPrefix?: string
  }>
  for (const item of items) {
    if (item.matchPrefix ? path.startsWith(item.matchPrefix) : path === item.path) return item.label
  }
  return '知阅启思'
})

const quickPacks = computed(() => {
  const base = subjectStore.packs.slice(0, 4)
  const active = subjectStore.activePack
  if (active && !base.some((p) => p.code === active.code)) {
    return [active, ...base.slice(0, 3)]
  }
  return base
})
const currentPath = computed(() => route.path)
const navListRef = ref<HTMLElement | null>(null)
const hoverPill = ref({ y: 0, h: 32, visible: false })

function isActive(item: { path: string; matchPrefix?: string }): boolean {
  if (item.matchPrefix) return currentPath.value.startsWith(item.matchPrefix)
  return currentPath.value === item.path
}

function syncFluidPill(targetEl?: HTMLElement | null) {
  const list = navListRef.value
  if (!list || collapsed.value) {
    hoverPill.value.visible = false
    return
  }
  const el = targetEl || (list.querySelector('.nav-item.active') as HTMLElement | null)
  if (!el) {
    hoverPill.value.visible = false
    return
  }
  const listRect = list.getBoundingClientRect()
  const elRect = el.getBoundingClientRect()
  hoverPill.value = {
    y: elRect.top - listRect.top + list.scrollTop,
    h: elRect.height,
    visible: true
  }
}

function onNavEnter(e: MouseEvent) {
  syncFluidPill(e.currentTarget as HTMLElement)
}

function onNavLeave() {
  syncFluidPill()
}

watch(currentPath, () => nextTick(() => syncFluidPill()))
watch(collapsed, () => nextTick(() => syncFluidPill()))

function toggleMode() {
  if (auth.demoMode) {
    if (auth.restoreLiveSession()) {
      toast.info('已切换至实时后端 API (/api)')
      return
    }
    auth.logout()
    router.push('/login')
    toast.info('实时模式需要登录：demo / demo1234')
    return
  }
  auth.enterDemoMode()
  toast.info('已切换至离线完整演示模式')
}

function handleLogout() {
  moreSheetOpen.value = false
  drawerOpen.value = false
  auth.logout()
  toast.info('已退出登录')
  void router.replace('/login')
}

async function syncSubjects() {
  const list = await api.listSubjects()
  subjectStore.setPacks(list)
}

onMounted(() => {
  void syncSubjects()
  nextTick(() => syncFluidPill())
})
watch(() => auth.demoMode, syncSubjects)
</script>

<template>
  <div class="app-shell">
    <a class="skip-link" href="#main-content">跳到主要内容</a>

    <!-- 移动端 App 顶栏：品牌印章 + 当前页标题 + 可点击学科胶囊 + 状态点 -->
    <header v-if="isMobile" class="mobile-topbar no-print">
      <button
        type="button"
        class="mobile-brand-seal"
        title="返回学情看板"
        aria-label="返回学情看板"
        @click="router.push('/dashboard')"
      >
        知
      </button>
      <span class="mobile-topbar__title">{{ currentTitle }}</span>
      <button type="button" class="mobile-topbar__subject" @click="catalogOpen = true">
        <span class="mobile-status-dot" :class="{ live: !auth.demoMode }" />
        <span>{{ subjectStore.activeLabel }}</span>
      </button>
    </header>

    <!-- 桌面端单侧边栏（手机端直接卸载，改由底部 5 槽 TabBar + Vaul 抽屉接管） -->
    <aside
      v-if="!isMobile"
      class="sidebar no-print"
      :class="{ collapsed: collapsed }"
    >
      <div class="side-head">
        <button type="button" class="brand-btn" title="知阅启思 · 返回总览" aria-label="知阅启思 · 返回学情看板" @click="router.push('/dashboard')">
          <span class="brand-seal">知</span>
          <span v-if="!collapsed" class="brand-copy">
            <strong>知阅启思</strong>
            <span :title="subjectStore.activeLabel">{{ subjectStore.activeLabel }}</span>
          </span>
        </button>

        <button
          v-if="!collapsed"
          type="button"
          class="toggle-btn"
          title="收起侧边栏"
          aria-label="收起侧边栏"
          @click="collapsed = true"
        >
          <PanelLeftClose :size="15" />
        </button>
      </div>

      <!-- 收起态：展开按钮直接位于左侧栏顶部，绝不悬浮遮挡主内容 -->
      <button
        v-if="collapsed"
        type="button"
        class="rail-btn rail-btn--toggle"
        title="展开侧边栏"
        aria-label="展开侧边栏"
        @click="collapsed = false"
      >
        <PanelLeftOpen :size="16" />
      </button>

      <!-- 快捷搜索 -->
      <button
        v-if="!collapsed"
        type="button"
        class="cmd-trigger"
        @click="cmdOpen = true"
      >
        <Search :size="13" />
        <span class="cmd-trigger__text">搜索页面、错题或考点…</span>
        <kbd class="cmd-trigger__kbd">⌘K</kbd>
      </button>
      <button
        v-else
        type="button"
        class="rail-btn"
        title="快捷搜索 (Ctrl+K)"
        aria-label="快捷搜索"
        @click="cmdOpen = true"
      >
        <Search :size="16" />
      </button>

      <!-- 导航列表 -->
      <nav ref="navListRef" class="nav-scroll" aria-label="主导航" @mouseleave="onNavLeave">
        <span
          v-show="hoverPill.visible && !collapsed"
          class="nav-fluid-pill"
          aria-hidden="true"
          :style="{ transform: `translateY(${hoverPill.y}px)`, height: `${hoverPill.h}px` }"
        />

        <template v-for="(group, gi) in navGroups" :key="group.label">
          <div v-if="!collapsed" class="group-label" :class="{ 'group-label--sep': gi > 0 }">
            {{ group.label }}
          </div>
          <div v-else-if="gi > 0" class="rail-sep" />

          <router-link
            v-for="item in group.items"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ active: isActive(item), 'nav-item--icon': collapsed }"
            :title="collapsed ? item.label : undefined"
            :aria-current="isActive(item) ? 'page' : undefined"
            @mouseenter="onNavEnter"
          >
            <component :is="item.icon" :size="collapsed ? 17 : 15" class="nav-item__icon" />
            <span v-if="!collapsed" class="nav-item__label">{{ item.label }}</span>
          </router-link>
        </template>

        <!-- 学科视角（展开态完整列表；收起态为知识包弹窗图标） -->
        <template v-if="!collapsed">
          <div class="group-label group-label--sep">学科视角</div>

          <button
            type="button"
            class="pack-item"
            :class="{ active: subjectStore.activeSubject === 'all' }"
            @click="subjectStore.setActiveSubject('all')"
          >
            <Layers :size="13" class="pack-icon" />
            <span class="pack-label">全学段聚合</span>
            <span class="pack-count num-tabular">{{ subjectStore.packs.length }}</span>
          </button>

          <button
            v-for="pack in quickPacks"
            :key="pack.code"
            type="button"
            class="pack-item"
            :class="{ active: subjectStore.activeSubject === pack.code }"
            @click="subjectStore.setActiveSubject(pack.code)"
          >
            <span class="pack-dot" :class="{ active: subjectStore.activeSubject === pack.code }" />
            <span class="pack-label">{{ pack.name }}</span>
            <span class="pack-count num-tabular">{{ pack.kpCount }}</span>
          </button>

          <button type="button" class="pack-add-btn" @click="catalogOpen = true">
            <Plus :size="13" />
            <span>全部 {{ subjectStore.packs.length }} 个知识包</span>
          </button>
        </template>
        <template v-else>
          <div class="rail-sep" />
          <button
            type="button"
            class="rail-btn"
            :title="`切换学科知识包（当前：${subjectStore.activeLabel}）`"
            @click="catalogOpen = true"
          >
            <Layers :size="16" />
          </button>
        </template>
      </nav>

      <!-- 底部系统工具与用户信息 -->
      <div class="side-foot">
        <template v-if="!collapsed">
          <div class="foot-actions">
            <button type="button" class="foot-mini-btn" title="返回产品首页" @click="router.push('/')">
              <Home :size="13" />
              <span>首页</span>
            </button>
            <button type="button" class="foot-mini-btn" @click="auditOpen = true">
              <ShieldCheck :size="13" />
              <span>审计</span>
            </button>
            <button
              type="button"
              class="foot-mini-btn"
              :class="{ live: !auth.demoMode }"
              @click="toggleMode"
            >
              <Wifi v-if="!auth.demoMode" :size="13" />
              <WifiOff v-else :size="13" />
              <span>{{ auth.demoMode ? '演示' : '实时' }}</span>
            </button>
          </div>
          <div class="user-row">
            <div class="user-avatar">{{ (auth.profile?.nickname || '学').slice(0, 1) }}</div>
            <div class="user-info">
              <div class="user-name">{{ auth.profile?.nickname || '演示学生' }}</div>
              <div class="user-meta">{{ subjectStore.activeLabel }}</div>
            </div>
            <button type="button" class="logout-btn" title="退出登录" aria-label="退出登录" @click="handleLogout">
              <LogOut :size="14" />
            </button>
          </div>
        </template>
        <template v-else>
          <button type="button" class="rail-btn" title="返回产品首页" aria-label="返回产品首页" @click="router.push('/')">
            <Home :size="16" />
          </button>
          <button type="button" class="rail-btn" title="评测与防幻觉审计" aria-label="评测与防幻觉审计" @click="auditOpen = true">
            <ShieldCheck :size="16" />
          </button>
          <button
            type="button"
            class="rail-btn"
            :class="{ live: !auth.demoMode }"
            :title="auth.demoMode ? '离线演示模式（点击切换）' : '实时后端 (/api)'"
            :aria-label="auth.demoMode ? '切换到实时后端' : '切换到离线演示模式'"
            @click="toggleMode"
          >
            <Wifi v-if="!auth.demoMode" :size="16" />
            <WifiOff v-else :size="16" />
          </button>
          <button
            type="button"
            class="rail-avatar"
            :title="`${auth.profile?.nickname || '演示学生'} · 退出登录`"
            aria-label="退出登录"
            @click="handleLogout"
          >
            {{ (auth.profile?.nickname || '学').slice(0, 1) }}
          </button>
        </template>
      </div>
    </aside>

    <!-- 右侧悬浮圆角主画布（滚动瞬间暂歇装饰动画让渡合成帧，停稳后自动恢复全部动效） -->
    <main id="main-content" class="main-canvas" tabindex="-1" @scroll.passive="onCanvasScroll">
      <div
        v-if="!isMobile"
        class="ambient-stage no-print"
        :style="{ left: collapsed ? '58px' : '216px' }"
        aria-hidden="true"
      >
        <span class="ambient-orb ambient-orb--a" />
        <span class="ambient-orb ambient-orb--b" />
      </div>
      <div class="main-canvas-inner">
        <!-- 渲染后端提示（仅软件渲染时出现，绝对定位不占布局、不推动内容） -->
        <div
          v-if="!isMobile && softwareRender && !hintDismissed"
          class="render-hint"
          role="status"
        >
          <span class="render-hint__dot" />
          <span class="render-hint__text">
            当前为<strong>{{ renderBackendLabel('software') }}</strong>，建议在浏览器设置开启图形加速以获得更流畅动画。
          </span>
          <button type="button" class="render-hint__close" aria-label="关闭提示" @click="dismissRenderHint">
            知道了
          </button>
        </div>
        <!-- 离线状态提示条（PWA/弱网断网时出现） -->
        <div v-if="!isOnline" class="offline-banner no-print" role="status">
          <WifiOff :size="13" />
          <span>当前处于离线状态：已缓存静态工作台，网络恢复后自动恢复同步与解析。</span>
        </div>
        <!-- 新版本提示（仅当服务端构建比当前页面新时出现；绝对定位不占布局） -->
        <UpdateNotice />
        <router-view v-slot="{ Component }">
          <KeepAlive :max="5" exclude="TaskDetailView">
            <component
              v-if="!routeSkeleton"
              :is="Component"
              :key="`${route.path}-${auth.demoMode ? 'demo' : 'live'}`"
            />
          </KeepAlive>
        </router-view>
        <div v-if="routeSkeleton" class="route-skeleton no-print" aria-hidden="true">
          <div class="skel-bar skel-bar--head" />
          <div class="skel-grid">
            <div v-for="i in 4" :key="i" class="skel-card" />
          </div>
          <div class="skel-bar skel-bar--block" />
          <div class="skel-bar skel-bar--tall" />
        </div>
      </div>
    </main>

    <EvalAuditDrawer v-if="auditOpen" v-model="auditOpen" />
    <SubjectCatalogDrawer v-if="catalogOpen" v-model="catalogOpen" />
    <CommandPalette
      v-if="cmdOpen && !isMobile"
      v-model="cmdOpen"
      @open-audit="auditOpen = true"
      @open-catalog="catalogOpen = true"
    />
    <MobileTabBar v-if="isMobile" @open-more="moreSheetOpen = true" />
    <MobileMoreSheet
      v-if="isMobile"
      v-model:open="moreSheetOpen"
      :demo-mode="auth.demoMode"
      :nickname="auth.profile?.nickname || '演示学生'"
      :active-subject-label="subjectStore.activeLabel"
      @open-catalog="catalogOpen = true"
      @open-audit="auditOpen = true"
      @toggle-mode="toggleMode"
      @logout="handleLogout"
    />
  </div>
</template>

<style scoped>
.app-shell {
  display: flex;
  height: 100vh;
  width: 100%;
  overflow: hidden;
  background: #0d1520;
}

.skip-link {
  position: fixed;
  top: 8px;
  left: 8px;
  z-index: 9999;
  padding: 8px 14px;
  border-radius: 8px;
  background: #2f94ea;
  color: #ffffff;
  font-size: 12.5px;
  font-weight: 600;
  text-decoration: none;
  transform: translateY(-160%);
}

.skip-link:focus-visible {
  transform: translateY(0);
  outline: 2px solid #ffffff;
  outline-offset: 2px;
}

/* 单一可折叠侧边栏（216px <-> 58px） */
.sidebar {
  width: 216px;
  flex-shrink: 0;
  background: #0f1926;
  display: flex;
  flex-direction: column;
  padding: 14px 12px 12px;
  gap: 10px;
  transition: width 0.22s cubic-bezier(0.16, 1, 0.3, 1), padding 0.22s ease;
  overflow: hidden;
}

.sidebar.collapsed {
  width: 58px;
  padding: 10px 6px 8px;
  align-items: center;
}

.side-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
}

.sidebar.collapsed .side-head {
  justify-content: center;
}

.brand-btn {
  display: flex;
  align-items: center;
  gap: 9px;
  border: none;
  background: transparent;
  padding: 2px;
  cursor: pointer;
  min-width: 0;
  text-align: left;
  font-family: var(--font-sans);
}

.brand-seal {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: linear-gradient(135deg, #2f94ea 0%, #1d64b8 100%);
  color: #ffffff;
  font-weight: 700;
  font-size: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  box-shadow: 0 2px 10px rgba(47, 148, 234, 0.36);
}

.brand-copy {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.brand-copy strong {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--ink-primary);
  line-height: 1.2;
}

.brand-copy span {
  font-size: 10.5px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.toggle-btn {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: var(--ink-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
}

.toggle-btn:hover {
  background: rgba(75, 163, 227, 0.12);
  color: var(--ink-primary);
}

.cmd-trigger {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  padding: 0 9px;
  min-height: 30px;
  border-radius: 7px;
  border: 1px solid var(--border-hairline);
  background: rgba(13, 21, 32, 0.65);
  color: var(--ink-muted);
  font-size: 11.5px;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease;
}

.cmd-trigger:hover {
  border-color: var(--border-strong);
  color: var(--ink-primary);
}

.cmd-trigger__text {
  flex: 1;
  text-align: left;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cmd-trigger__kbd {
  font-family: var(--font-mono);
  font-size: 11px;
  padding: 1px 5px;
  border-radius: 4px;
  background: rgba(75, 163, 227, 0.12);
  color: #7cd4fd;
}

/* 导航滚动区 */
.nav-scroll {
  position: relative;
  flex: 1;
  width: 100%;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.sidebar.collapsed .nav-scroll {
  align-items: center;
  gap: 3px;
}

.nav-fluid-pill {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  border-radius: 7px;
  background: rgba(75, 163, 227, 0.16);
  border: 1px solid rgba(75, 163, 227, 0.3);
  pointer-events: none;
  z-index: 0;
  transition: transform 0.26s cubic-bezier(0.16, 1, 0.3, 1), height 0.18s ease;
}

.group-label {
  position: relative;
  z-index: 1;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-subtle);
  padding: 4px 8px 3px;
}

.group-label--sep {
  margin-top: 8px;
  padding-top: 9px;
  border-top: 1px solid rgba(41, 61, 84, 0.5);
}

.rail-sep {
  width: 24px;
  height: 1px;
  background: rgba(41, 61, 84, 0.65);
  margin: 4px 0;
}

.nav-item {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 7px 9px;
  border-radius: 7px;
  border: 1px solid transparent;
  text-decoration: none;
  color: var(--ink-secondary);
  font-size: 12.5px;
  font-weight: 500;
  transition: color 0.14s ease, background-color 0.14s ease, border-color 0.14s ease;
}

.nav-item:hover {
  color: var(--ink-primary);
}

.nav-item.active {
  color: #ffffff;
  font-weight: 600;
}

.nav-item--icon {
  width: 38px;
  height: 38px;
  padding: 0;
  justify-content: center;
  border-radius: 9px;
}

.nav-item--icon:hover {
  background: rgba(75, 163, 227, 0.1);
}

.nav-item--icon.active {
  background: rgba(75, 163, 227, 0.2);
  border-color: rgba(75, 163, 227, 0.38);
}

.nav-item__icon {
  color: var(--ink-muted);
  flex-shrink: 0;
}

.nav-item.active .nav-item__icon {
  color: #5faee3;
}

.nav-item__label {
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* 学科视角 */
.pack-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 6px 9px;
  border-radius: 7px;
  border: none;
  background: transparent;
  color: var(--ink-secondary);
  font-size: 12px;
  font-family: var(--font-sans);
  text-align: left;
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.pack-item:hover {
  background: rgba(255, 255, 255, 0.04);
  color: var(--ink-primary);
}

.pack-item.active {
  color: #7cd4fd;
  font-weight: 600;
}

.pack-item.active .pack-count {
  color: #7cd4fd;
}

.pack-icon {
  color: var(--ink-muted);
  flex-shrink: 0;
}

.pack-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #4e6b8a;
  margin: 0 4px;
  flex-shrink: 0;
}

.pack-dot.active {
  background: #4ba3e3;
  box-shadow: 0 0 8px rgba(75, 163, 227, 0.85);
}

.pack-label {
  flex: 1;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.pack-count {
  font-size: 11px;
  color: var(--ink-subtle);
}

.pack-add-btn {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  padding: 6px 9px;
  margin-top: 2px;
  border-radius: 7px;
  border: none;
  background: transparent;
  color: var(--ink-subtle);
  font-size: 11.5px;
  font-family: var(--font-sans);
  cursor: pointer;
}

.pack-add-btn:hover {
  background: rgba(75, 163, 227, 0.08);
  color: #5faee3;
}

/* 收起态图标按钮 */
.rail-btn {
  width: 38px;
  height: 36px;
  border-radius: 9px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--ink-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  transition: background-color 0.14s ease, color 0.14s ease, border-color 0.14s ease;
}

.rail-btn:hover {
  background: rgba(75, 163, 227, 0.12);
  color: var(--ink-primary);
}

.rail-btn--toggle {
  border-color: rgba(41, 61, 84, 0.7);
  background: rgba(20, 30, 43, 0.65);
  color: #7cd4fd;
}

.rail-btn.live {
  color: var(--jade);
}

.rail-avatar {
  width: 32px;
  height: 32px;
  padding: 0;
  flex-shrink: 0;
  border-radius: 8px;
  border: 1px solid rgba(75, 163, 227, 0.34);
  background: rgba(75, 163, 227, 0.16);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  line-height: 1;
  font-size: 13px;
  color: #7cd4fd;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}

/* 底部工具与用户 */
.side-foot {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 8px;
  border-top: 1px solid rgba(41, 61, 84, 0.55);
}

.sidebar.collapsed .side-foot {
  align-items: center;
  gap: 5px;
}

.foot-actions {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 5px;
}

.foot-mini-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 5px 4px;
  border-radius: 6px;
  border: 1px solid rgba(41, 61, 84, 0.65);
  background: rgba(16, 26, 38, 0.6);
  white-space: nowrap;
  color: var(--ink-muted);
  font-size: 11px;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: color 0.14s ease, border-color 0.14s ease;
}

.foot-mini-btn:hover {
  border-color: var(--border-strong);
  color: var(--ink-primary);
}

.foot-mini-btn.live {
  color: var(--jade);
  border-color: rgba(45, 212, 191, 0.32);
}

.user-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 2px 2px 0;
}

.user-avatar {
  width: 26px;
  height: 26px;
  border-radius: 7px;
  background: rgba(75, 163, 227, 0.18);
  border: 1px solid rgba(75, 163, 227, 0.34);
  color: #7cd4fd;
  font-size: 11.5px;
  font-weight: 700;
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
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.user-meta {
  font-size: 10.5px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.logout-btn {
  width: 34px;
  height: 34px;
  border-radius: 8px;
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

/* 悬浮圆角主画布 */
.main-canvas {
  position: relative;
  flex: 1;
  min-width: 0;
  height: calc(100vh - 16px);
  margin: 8px 8px 8px 0;
  border-radius: 14px;
  border: 1px solid rgba(46, 67, 92, 0.85);
  overflow-y: auto;
  overflow-x: hidden;
  /* 常驻滚动条槽位：数据加载完成前后内容高度会跨过滚动阈值，
     不预留槽位时滚动条出现/消失会让整页内容宽度瞬间变化约 10px，
     视觉上就是页面一打开「上面的东西在收缩」。 */
  scrollbar-gutter: stable;
  background: var(--bg-canvas);
  box-shadow: 0 12px 36px rgba(3, 8, 16, 0.45);
}

.main-canvas:focus {
  outline: none;
}

.main-canvas-inner {
  position: relative;
  z-index: 1;
  height: 100%;
}

/* 首访骨架：只在首次进入页面时出现一两帧，给点击一个即时反馈 */
.route-skeleton {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 18px 22px;
  animation: skelFade 0.16s ease-out;
}

.skel-bar,
.skel-card {
  border-radius: 10px;
  background: linear-gradient(100deg, rgba(41, 61, 84, 0.5) 30%, rgba(58, 86, 114, 0.72) 50%, rgba(41, 61, 84, 0.5) 70%);
  background-size: 220% 100%;
  animation: skelShine 1.1s linear infinite;
}

.skel-bar--head {
  height: 66px;
  max-width: 760px;
}

.skel-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.skel-card {
  height: 96px;
}

.skel-bar--block {
  height: 220px;
}

.skel-bar--tall {
  height: 300px;
}

@keyframes skelShine {
  from {
    background-position: 120% 0;
  }
  to {
    background-position: -120% 0;
  }
}

@keyframes skelFade {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@media (max-width: 900px) {
  .skel-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.ambient-stage {
  position: fixed;
  top: 8px;
  right: 8px;
  bottom: 8px;
  border-radius: 14px;
  overflow: hidden;
  pointer-events: none;
  z-index: 0;
  contain: strict;
  transition: left 0.22s cubic-bezier(0.16, 1, 0.3, 1);
}

.ambient-orb {
  position: absolute;
  border-radius: 50%;
  opacity: 0.2;
  will-change: transform;
}

.ambient-orb--a {
  width: 520px;
  height: 380px;
  top: -120px;
  right: 8%;
  background: radial-gradient(circle, rgba(56, 189, 248, 0.34) 0%, rgba(56, 189, 248, 0.1) 42%, transparent 72%);
  animation: oceanDriftA 26s ease-in-out infinite alternate;
}

.ambient-orb--b {
  width: 460px;
  height: 340px;
  bottom: -110px;
  left: 6%;
  background: radial-gradient(circle, rgba(45, 212, 191, 0.24) 0%, rgba(45, 212, 191, 0.08) 44%, transparent 72%);
  animation: oceanDriftB 32s ease-in-out infinite alternate;
}

/* 滚动与切后台的暂停由 html 上的状态类统一控制（见 main.css 的节能开关） */

@keyframes oceanDriftA {
  0% {
    transform: translate3d(0, 0, 0);
  }
  100% {
    transform: translate3d(-48px, 32px, 0);
  }
}

@keyframes oceanDriftB {
  0% {
    transform: translate3d(0, 0, 0);
  }
  100% {
    transform: translate3d(56px, -28px, 0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .ambient-orb {
    animation: none !important;
  }
}

/* 全型号手机（≤640px）与横屏小手机（≤900x460）：顶部栏 + 底部 5 槽 TabBar */
@media (max-width: 640px), (max-width: 900px) and (max-height: 460px) {
  .app-shell {
    flex-direction: column;
    height: 100vh;
    height: 100dvh;
    min-height: 0;
    overflow: hidden;
  }
  .main-canvas {
    flex: 1;
    min-height: 0;
    height: auto;
    margin: 0;
    border-radius: 0;
    border: none;
    overflow-y: auto;
    overflow-x: hidden;
    scrollbar-gutter: auto;
    scrollbar-width: none;
    padding-bottom: 0;
  }
  .main-canvas-inner {
    height: auto;
    min-height: 100%;
    padding-bottom: calc(128px + var(--safe-bottom));
  }
  @media (max-height: 460px) {
    .main-canvas-inner {
      padding-bottom: calc(82px + var(--safe-bottom));
    }
  }
  .main-canvas::-webkit-scrollbar {
    display: none;
  }
  .ambient-stage {
    display: none;
  }
  .mobile-topbar {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-shrink: 0;
    height: calc(52px + var(--safe-top));
    padding: var(--safe-top) calc(12px + var(--safe-right)) 0 calc(12px + var(--safe-left));
    background: var(--bg-sidebar);
    border-bottom: 1px solid rgba(46, 67, 92, 0.85);
  }
  .mobile-brand-seal {
    width: 30px;
    height: 30px;
    border-radius: 8px;
    border: none;
    background: linear-gradient(135deg, #2f94ea 0%, #1d64b8 100%);
    color: #ffffff;
    font-weight: 700;
    font-size: 14px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    cursor: pointer;
  }
  .mobile-topbar__title {
    flex: 1;
    min-width: 0;
    font-size: 14.5px;
    font-weight: 600;
    color: var(--ink-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .mobile-topbar__subject {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    flex-shrink: 0;
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid rgba(56, 189, 248, 0.25);
    background: rgba(15, 25, 38, 0.85);
    font-size: 11.5px;
    color: #cbd5e1;
    font-family: var(--font-sans);
    cursor: pointer;
  }
  .mobile-status-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #94a3b8;
  }
  .mobile-status-dot.live {
    background: #2dd4bf;
    box-shadow: 0 0 6px rgba(45, 212, 191, 0.7);
  }
}

.offline-banner {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 7px 14px;
  margin-bottom: 10px;
  border-radius: 10px;
  background: rgba(245, 183, 49, 0.14);
  border: 1px solid rgba(245, 183, 49, 0.35);
  color: #fde68a;
  font-size: 12px;
}

/* 渲染后端提示条：仅软件渲染时在画布顶部流内单行呈现，绝不悬浮遮挡图表与发送按钮 */
.render-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 10px 22px 0;
  padding: 6px 12px;
  border: 1px solid var(--amber-border);
  border-radius: 6px;
  background: rgba(245, 183, 49, 0.08);
  font-size: 11.5px;
  line-height: 1.45;
  color: var(--ink-secondary);
}

.render-hint__dot {
  width: 7px;
  height: 7px;
  flex-shrink: 0;
  border-radius: 50%;
  background: var(--amber);
  box-shadow: 0 0 8px rgba(245, 183, 49, 0.6);
}

.render-hint__text {
  flex: 1;
  min-width: 0;
}

.render-hint__text strong {
  color: var(--amber);
  font-weight: 600;
}

.render-hint__close {
  flex-shrink: 0;
  padding: 4px 10px;
  border: 1px solid var(--amber-border);
  border-radius: 999px;
  background: transparent;
  color: var(--amber);
  font-size: 11.5px;
  cursor: pointer;
  white-space: nowrap;
}

.render-hint__close:hover {
  background: var(--amber-soft);
}
</style>
