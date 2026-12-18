import { computed, ref } from 'vue'

/**
 * 多端适配：统一断点与设备状态判定（与 src/styles/responsive.css 的 --bp-* 一一对应）。
 *
 * 断点覆盖：
 *   ≤380px        小屏手机      isSmallPhone     （iPhone SE / 小屏安卓，进一步压缩留白）
 *   ≤640px        全型号手机    isMobile         （竖屏全型号手机，或横屏小手机）
 *   ≤900x460      横屏手机      isLandscapePhone （沿用移动端紧凑壳，避免压扁正文）
 *   641px–1024px  平板 / 折叠屏 isTablet         （统一 60px 左侧图标栏 + 手写草稿板联动）
 *   >1024px       桌面端        isDesktop        （完整多栏看板、Ctrl+V 粘贴、快捷键工作流）
 */

const SMALL_PHONE = 380
const MOBILE = 640
const NARROW = 900
const TABLET = 1024
const COMPACT = 1280
const LANDSCAPE_MAX_H = 460

const width = ref(typeof window === 'undefined' ? 1440 : window.innerWidth)
const height = ref(typeof window === 'undefined' ? 900 : window.innerHeight)
const online = ref(typeof navigator === 'undefined' ? true : navigator.onLine !== false)

let listeners = 0
let bound = false

function sync() {
  width.value = window.innerWidth
  height.value = window.innerHeight
}

function syncOnline() {
  online.value = navigator.onLine !== false
}

function bind() {
  if (bound || typeof window === 'undefined') return
  bound = true
  window.addEventListener('resize', sync, { passive: true })
  window.addEventListener('orientationchange', sync, { passive: true })
  window.addEventListener('online', syncOnline)
  window.addEventListener('offline', syncOnline)
}

function unbind() {
  if (!bound || listeners > 0 || typeof window === 'undefined') return
  bound = false
  window.removeEventListener('resize', sync)
  window.removeEventListener('orientationchange', sync)
  window.removeEventListener('online', syncOnline)
  window.removeEventListener('offline', syncOnline)
}

export function useViewport() {
  listeners += 1
  bind()

  const isSmallPhone = computed(() => width.value <= SMALL_PHONE)
  const isLandscapePhone = computed(
    () => width.value <= NARROW && height.value <= LANDSCAPE_MAX_H
  )
  const isMobile = computed(() => width.value <= MOBILE || isLandscapePhone.value)
  const isNarrow = computed(() => width.value <= NARROW && !isMobile.value)
  const isTablet = computed(() => width.value > MOBILE && width.value <= TABLET && !isLandscapePhone.value)
  const isCompact = computed(() => width.value <= COMPACT && width.value > TABLET)
  const isDesktop = computed(() => width.value > TABLET && !isLandscapePhone.value)
  const isOnline = computed(() => online.value)

  return {
    width,
    height,
    isSmallPhone,
    isLandscapePhone,
    isMobile,
    isNarrow,
    isTablet,
    isCompact,
    isDesktop,
    isOnline
  }
}

/** 组件卸载时调用，回收共享监听引用计数 */
export function releaseViewport() {
  listeners = Math.max(0, listeners - 1)
  unbind()
}
