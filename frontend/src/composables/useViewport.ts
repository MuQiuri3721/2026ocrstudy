import { computed, ref } from 'vue'

/**
 * 多端适配：统一断点判定（与 src/styles/responsive.css 的 --bp-* 一一对应）。
 *
 * 断点：
 *   ≤560px   手机      isMobile  —— 侧栏改抽屉（横向标签栏在小屏已放不下 8 个入口）
 *   ≤900px   窄屏      isNarrow  —— 侧栏改顶部横向滚动标签栏（AppLayout 既有行为）
 *   ≤1024px  平板      isTablet  —— 侧栏收成图标条
 *   ≤1280px  紧凑桌面  isCompact —— 多列页面收拢
 *
 * 监听器是模块级单例：多个组件同时用也只挂一个 resize 监听。
 */

const MOBILE = 560
const NARROW = 900
const TABLET = 1024
const COMPACT = 1280

const width = ref(typeof window === 'undefined' ? 1440 : window.innerWidth)
const height = ref(typeof window === 'undefined' ? 900 : window.innerHeight)

let listeners = 0
let bound = false

function sync() {
  width.value = window.innerWidth
  height.value = window.innerHeight
}

function bind() {
  if (bound) return
  bound = true
  window.addEventListener('resize', sync, { passive: true })
  window.addEventListener('orientationchange', sync, { passive: true })
}

function unbind() {
  if (!bound || listeners > 0) return
  bound = false
  window.removeEventListener('resize', sync)
  window.removeEventListener('orientationchange', sync)
}

export function useViewport() {
  listeners += 1
  bind()

  const isMobile = computed(() => width.value <= MOBILE)
  const isNarrow = computed(() => width.value <= NARROW && width.value > MOBILE)
  const isTablet = computed(() => width.value <= TABLET && width.value > NARROW)
  const isCompact = computed(() => width.value <= COMPACT && width.value > TABLET)
  const isDesktop = computed(() => width.value > TABLET)

  return { width, height, isMobile, isNarrow, isTablet, isCompact, isDesktop }
}

/** 组件卸载时调用，回收共享监听引用计数 */
export function releaseViewport() {
  listeners = Math.max(0, listeners - 1)
  unbind()
}
