<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ChevronUp } from 'lucide-vue-next'

export interface FolderNavItem {
  label: string
  path: string
}

const props = withDefaults(
  defineProps<{
    items: FolderNavItem[]
    label?: string
    sublabel?: string
    light?: boolean
  }>(),
  { label: '菜单', sublabel: '' }
)

const router = useRouter()
const open = ref(false)
const hovering = ref(false)
const hidden = ref(false)
const root = ref<HTMLElement | null>(null)
const activePath = computed(() => router.currentRoute.value.path)
const expanded = computed(() => open.value || hovering.value)
const viewport = ref({ w: typeof window !== 'undefined' ? window.innerWidth : 1440, h: typeof window !== 'undefined' ? window.innerHeight : 900 })

/* ---------- 位置：可拖动 + 记住位置 ---------- */
const W = 132
const H = 104
const pos = ref({ x: 0, y: 0 })
const clampPos = (x: number, y: number) => ({
  x: Math.min(Math.max(8, viewport.value.w - W - 8), Math.max(8, x)),
  y: Math.min(Math.max(8, viewport.value.h - H - 8), Math.max(8, y))
})
const place = () => {
  try {
    const raw = localStorage.getItem('zhiyue_folder_nav')
    if (raw) {
      const p = JSON.parse(raw) as { x: number; y: number }
      if (Number.isFinite(p.x) && Number.isFinite(p.y)) {
        pos.value = clampPos(p.x, p.y)
        return
      }
    }
  } catch {
    /* ignore */
  }
  pos.value = clampPos(viewport.value.w - W - 26, viewport.value.h - H - 24)
}

let dragging = false
let moved = false
/* 拖动结束后浏览器仍会补发一次 click，必须吞掉，否则松手瞬间会把菜单切回收起 */
let suppressClick = false
let startX = 0
let startY = 0
let originX = 0
let originY = 0

const DRAG_THRESHOLD = 8 // 触屏抖动余量：4px 太敏感，轻点也会被判成拖动

const onDown = (e: PointerEvent) => {
  if (e.button !== 0) return
  dragging = true
  moved = false
  suppressClick = false
  startX = e.clientX
  startY = e.clientY
  originX = pos.value.x
  originY = pos.value.y
  window.addEventListener('pointermove', onMove)
  window.addEventListener('pointerup', onUp)
  window.addEventListener('pointercancel', onUp)
}
const onMove = (e: PointerEvent) => {
  if (!dragging) return
  const dx = e.clientX - startX
  const dy = e.clientY - startY
  if (!moved && Math.hypot(dx, dy) < DRAG_THRESHOLD) return
  moved = true
  e.preventDefault()
  pos.value = clampPos(originX + dx, originY + dy)
}
const onUp = () => {
  window.removeEventListener('pointermove', onMove)
  window.removeEventListener('pointerup', onUp)
  window.removeEventListener('pointercancel', onUp)
  if (!dragging) return
  dragging = false
  if (moved) {
    localStorage.setItem('zhiyue_folder_nav', JSON.stringify(pos.value))
    suppressClick = true
    // 兜底释放：某些浏览器拖动后不补发 click，避免长时间吞点击
    window.setTimeout(() => {
      suppressClick = false
    }, 350)
  }
  moved = false
}

const onContextMenu = () => {
  open.value = false
  hidden.value = true
  localStorage.setItem('zhiyue_folder_nav_hidden', '1')
}
const restore = () => {
  hidden.value = false
  localStorage.removeItem('zhiyue_folder_nav_hidden')
}

/* ---------- 药丸布局 ---------- */
const PAD = 26
const CHAR = 13
const GAP = 9
const ROW = 42
const SPREAD = 236
const LIFT = 16

const jitter = (i: number) => {
  const x = Math.sin(i * 12.9898 + 4.1414) * 43758.5453
  return x - Math.floor(x)
}

const positions = computed(() => {
  const rows: { i: number; w: number }[][] = []
  let row: { i: number; w: number }[] = []
  let width = 0
  props.items.forEach((item, i) => {
    const w = PAD * 2 + item.label.length * CHAR
    if (row.length && width + GAP + w > SPREAD) {
      rows.push(row)
      row = []
      width = 0
    }
    row.push({ i, w })
    width += (row.length > 1 ? GAP : 0) + w
  })
  if (row.length) rows.push(row)

  const out: { x: number; y: number; r: number }[] = []
  rows.forEach((r, ri) => {
    const total = r.reduce((s, it) => s + it.w, 0) + GAP * (r.length - 1)
    let x = -total / 2
    const shift = (ri % 2 ? 1 : -1) * Math.min(14, SPREAD * 0.06)
    r.forEach(({ i, w }) => {
      const j = jitter(i)
      out[i] = { x: x + w / 2 + shift + (j - 0.5) * 6, y: -LIFT - ri * ROW - j * 5, r: (j * 2 - 1) * 6 }
      x += w + GAP
    })
  })
  return out
})

const sub = computed(() => props.sublabel || `${props.items.length} 个入口`)

// 让药丸组不越出右边界
const fanShift = computed(() => {
  const right = pos.value.x + W / 2 + SPREAD / 2 + 20
  const over = right - viewport.value.w
  return over > 0 ? -over : 0
})

const onFolderClick = () => {
  if (suppressClick) {
    suppressClick = false
    return
  }
  open.value = !open.value
}

const go = (path: string) => {
  if (moved) return
  open.value = false
  if (router.currentRoute.value.path !== path) router.push(path)
}

const onDocPointer = (e: PointerEvent) => {
  if (!open.value) return
  if (root.value && !root.value.contains(e.target as Node)) open.value = false
}

function onResize() {
  viewport.value = { w: window.innerWidth, h: window.innerHeight }
  pos.value = clampPos(pos.value.x, pos.value.y)
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && expanded.value) open.value = false
}

onMounted(() => {
  place()
  window.addEventListener('pointerdown', onDocPointer)
  window.addEventListener('resize', onResize, { passive: true })
  window.addEventListener('keydown', onKeydown)
  hidden.value = localStorage.getItem('zhiyue_folder_nav_hidden') === '1'
})
onBeforeUnmount(() => {
  window.removeEventListener('pointerdown', onDocPointer)
  window.removeEventListener('resize', onResize)
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <div
    ref="root"
    :class="[
      'fnav',
      { 'is-light': light, 'is-open': expanded, 'is-hidden': hidden, 'is-dragging': dragging }
    ]"
    :style="{ left: `${pos.x}px`, top: `${pos.y}px` }"
    @contextmenu.prevent="onContextMenu"
    @pointerenter="hovering = true"
    @pointerleave="hovering = false"
  >
    <div class="fnav__cloud" aria-hidden="true">
      <button
        v-for="(item, i) in items"
        :key="item.path"
        type="button"
        class="fnav__pill"
        :class="{ 'is-current': activePath === item.path }"
        :style="{
          '--i': i,
          '--x': `${positions[i].x.toFixed(1)}px`,
          '--y': `${positions[i].y.toFixed(1)}px`,
          '--r': `${positions[i].r.toFixed(2)}deg`
        }"
        :tabindex="expanded ? 0 : -1"
        @click.stop="go(item.path)"
      >
        {{ item.label }}
      </button>
    </div>

    <button
      type="button"
      class="fnav__folder"
      :aria-expanded="expanded"
      :aria-label="expanded ? `收起${label}菜单` : `展开${label}菜单`"
      @pointerdown="onDown"
      @click="onFolderClick"
    >
      <span class="fnav__back" aria-hidden="true" />
      <span class="fnav__paper" aria-hidden="true" />
      <span class="fnav__front">
        <span class="fnav__label">{{ label }}</span>
        <span class="fnav__sub">{{ sub }}</span>
        <ChevronUp :size="12" class="fnav__chev" />
      </span>
    </button>
  </div>

  <button v-if="hidden" type="button" class="fnav__tab" title="展开菜单" aria-label="恢复被隐藏的菜单" @click="restore">
    <span />
  </button>
</template>

<style scoped>
.fnav {
  position: fixed;
  z-index: 40;
  width: 148px;
  padding-top: 12px;
  font-size: 12.5px;
  line-height: 1;
  transition: opacity 0.24s ease;
}

.fnav.is-hidden {
  opacity: 0;
  pointer-events: none;
}

.fnav__folder {
  position: relative;
  display: block;
  width: 148px;
  height: 92px;
  padding: 0;
  border: 0;
  background: transparent;
  cursor: grab;
  outline: none;
  touch-action: none;
}

.fnav.is-dragging .fnav__folder {
  cursor: grabbing;
}

.fnav__back {
  position: absolute;
  inset: 0;
  z-index: 0;
  border-radius: 12px;
  background: #1c1b1f;
  box-shadow: 0 18px 40px -18px rgba(0, 0, 0, 0.6);
  transition: background 0.3s ease;
}

.fnav__back::before {
  content: '';
  position: absolute;
  top: -11px;
  left: 0;
  width: 42%;
  height: 20px;
  border-radius: 10px 10px 0 0;
  background: inherit;
}

.fnav__paper {
  position: absolute;
  top: 12%;
  left: 9%;
  right: 9%;
  height: 46%;
  border-radius: 6px;
  background: #f3efe6;
  opacity: 0;
  transform: translateY(9px);
  transition: transform 0.3s cubic-bezier(0.23, 1, 0.32, 1), opacity 0.2s ease;
}

.fnav__front {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 2;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  gap: 4px;
  height: 76%;
  padding: 13px 15px;
  border-radius: 12px;
  background: linear-gradient(180deg, #2a282d, #201f23 62%);
  color: #f3efe6;
  box-shadow: 0 -10px 24px rgba(0, 0, 0, 0.3);
  transform: perspective(600px) rotateX(-14deg);
  transform-origin: 50% 100%;
  transition: transform 0.44s cubic-bezier(0.23, 1, 0.32, 1);
}

.fnav__label {
  font-weight: 600;
  letter-spacing: 0.04em;
}

.fnav__sub {
  font-size: 10.5px;
  color: #8e8a83;
}

.fnav__chev {
  position: absolute;
  top: 12px;
  right: 12px;
  color: #8e8a83;
  transition: transform 0.32s ease, color 0.2s ease;
}

.fnav.is-open .fnav__front {
  transform: perspective(600px) rotateX(-30deg);
}

.fnav.is-open .fnav__paper {
  opacity: 1;
  transform: translateY(0);
}

.fnav.is-open .fnav__chev {
  transform: rotate(180deg);
  color: #e8433b;
}

.fnav.is-open .fnav__back {
  background: #141317;
}

.fnav__cloud {
  position: absolute;
  left: 50%;
  bottom: 92px;
  width: 0;
  height: 0;
  z-index: 1;
}

.fnav__pill {
  position: absolute;
  top: 0;
  left: 50%;
  height: 30px;
  padding: 0 13px;
  border: 1px solid rgba(243, 239, 230, 0.16);
  border-radius: 15px;
  background: #211f24;
  color: #e6e2d9;
  font-size: 12px;
  white-space: nowrap;
  cursor: pointer;
  opacity: 0;
  pointer-events: none;
  transform: translate(-50%, 30px) scale(0.68);
  transform-origin: 50% 50%;
  transition:
    transform 0.3s cubic-bezier(0.23, 1, 0.32, 1) calc((6 - var(--i)) * 12ms),
    opacity 0.16s ease calc((6 - var(--i)) * 12ms),
    border-color 0.2s ease,
    color 0.2s ease;
}

.fnav.is-open .fnav__pill {
  opacity: 1;
  pointer-events: auto;
  transform: translate(calc(-50% + var(--x)), var(--y)) rotate(var(--r)) scale(1);
  transition:
    transform 0.48s cubic-bezier(0.34, 1.56, 0.64, 1) calc(var(--i) * 34ms),
    opacity 0.18s ease calc(var(--i) * 34ms),
    border-color 0.2s ease,
    color 0.2s ease;
}

.fnav.is-open .fnav__pill:hover {
  border-color: #e8433b;
  color: #fff;
}

.fnav__pill.is-current {
  border-color: rgba(232, 67, 59, 0.7);
  color: #e8433b;
}

.fnav__tab {
  position: fixed;
  right: 0;
  top: 50%;
  z-index: 39;
  width: 22px;
  height: 78px;
  margin-top: -39px;
  padding: 0;
  border: 1px solid rgba(243, 239, 230, 0.14);
  border-right: 0;
  border-radius: 10px 0 0 10px;
  background: #1c1b1f;
  cursor: pointer;
  transition: background 0.2s ease, width 0.2s ease;
}

.fnav__tab span {
  display: block;
  width: 3px;
  height: 22px;
  margin: 0 auto;
  border-radius: 2px;
  background: #e8433b;
  opacity: 0.75;
}

.fnav__tab:hover {
  width: 28px;
  background: #232127;
}

@media (prefers-reduced-motion: reduce) {
  .fnav__pill,
  .fnav.is-open .fnav__pill,
  .fnav__front,
  .fnav__paper {
    transition: opacity 0.18s ease;
  }

  .fnav.is-open .fnav__pill {
    transform: translate(calc(-50% + var(--x)), var(--y)) scale(1);
  }
}

/* 浅色页面皮肤 */
.fnav.is-light .fnav__paper,
.fnav.is-light .fnav__front,
.fnav.is-light .fnav__back {
  background: #f7f7f4;
  border-color: #d6d5cf;
  box-shadow: 0 16px 30px -22px rgba(23, 24, 26, 0.55);
}

.fnav.is-light .fnav__label {
  color: #17181a;
}

.fnav.is-light .fnav__sub {
  color: #6e6d68;
}

.fnav.is-light .fnav__pill {
  background: #fbfbf9;
  color: #17181a;
  border-color: #d6d5cf;
  box-shadow: 0 10px 18px -14px rgba(23, 24, 26, 0.6);
}

.fnav.is-light .fnav__pill.is-active {
  color: #b42318;
  border-color: rgba(180, 35, 24, 0.42);
  background: #fef3f2;
}

.fnav.is-light .fnav__tab {
  background: #f7f7f4;
  color: #17181a;
  border-color: #d6d5cf;
}

/* 形状收敛：去掉"文件夹舌头"，改成一枚圆角回形块 */
.fnav {
  width: 132px;
}

.fnav__back {
  display: none;
}

.fnav__paper {
  inset: 3px;
  border-radius: 15px;
}

.fnav__folder {
  width: 132px;
  height: 88px;
}

.fnav__front {
  border-radius: 17px;
  padding: 13px 13px 12px;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.07),
    0 20px 36px -26px rgba(8, 8, 12, 0.9);
}

.fnav__label {
  font-size: 13px;
  letter-spacing: 0.01em;
}

.fnav__sub {
  margin-top: 2px;
  font-size: 10px;
  letter-spacing: 0.02em;
}

.fnav__chev {
  margin-left: auto;
  opacity: 0.45;
}

.fnav__pill {
  border-radius: 999px;
}

/* 深色默认肤（is-light 之外） */
.fnav:not(.is-light) .fnav__front {
  background: #17161b;
  color: #f3efe6;
  border-color: rgba(243, 239, 230, 0.1);
}

.fnav:not(.is-light) .fnav__paper {
  background: #201e26;
}

.fnav:not(.is-light) .fnav__sub {
  color: rgba(243, 239, 230, 0.48);
}

.fnav:not(.is-light) .fnav__chev {
  color: rgba(243, 239, 230, 0.45);
}

.fnav:not(.is-light) .fnav__pill {
  background: rgba(23, 22, 27, 0.94);
  border-color: rgba(243, 239, 230, 0.14);
  color: rgba(243, 239, 230, 0.82);
}

.fnav:not(.is-light) .fnav__pill.is-current {
  border-color: rgba(232, 67, 59, 0.6);
  color: #f3efe6;
}

.fnav:not(.is-light) .fnav__tab {
  background: #17161b;
  border-color: rgba(243, 239, 230, 0.14);
}

/* 收起态：缩成右侧小标签，不挡内容；悬停/点击才展开 */
.fnav {
  transition: none;
}

.fnav:not(.is-open) .fnav__folder {
  width: 46px;
  height: 68px;
  padding: 0;
  border-radius: 14px;
}

.fnav:not(.is-open) .fnav__front {
  padding: 0;
  align-items: center;
  justify-content: center;
}

.fnav:not(.is-open) .fnav__label {
  writing-mode: vertical-rl;
  text-orientation: upright;
  letter-spacing: 0.16em;
  font-size: 10.5px;
}

.fnav:not(.is-open) .fnav__sub,
.fnav:not(.is-open) .fnav__chev,
.fnav:not(.is-open) .fnav__back {
  display: none;
}

.fnav:not(.is-open) .fnav__paper {
  inset: 3px;
  border-radius: 12px;
}
</style>
