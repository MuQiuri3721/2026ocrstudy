<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

interface OrbitItem {
  label: string
  value: number
}

const props = withDefaults(
  defineProps<{
    items: OrbitItem[]
    radiusX?: number
    radiusY?: number
    duration?: number
    tilt?: number
  }>(),
  { radiusX: 150, radiusY: 54, duration: 52, tilt: -8 }
)

const angle = ref(0)
const hovered = ref(false)
const hostW = ref(0)
const rootEl = ref<HTMLElement | null>(null)
let ro: ResizeObserver | null = null
const reduced =
  typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

let raf = 0
let last = 0
let dragFrom: { x: number; angle: number } | null = null

const toneOf = (v: number) => (v < 50 ? 'danger' : v < 70 ? 'warn' : 'ok')

/* 只按容器宽度收横向半径；纵向保持不变，避免卡片压到环心文字 */
const rx = computed(() => {
  if (!hostW.value) return props.radiusX
  return Math.min(props.radiusX, Math.max(120, (hostW.value - 96) / 2))
})
const ry = computed(() => props.radiusY)

const points = computed(() => {
  const n = Math.max(1, props.items.length)
  const rad = (props.tilt * Math.PI) / 180
  const cos = Math.cos(rad)
  const sin = Math.sin(rad)
  return props.items.map((item, i) => {
    const a = angle.value + (i / n) * Math.PI * 2
    const x = Math.cos(a) * rx.value
    const y = Math.sin(a) * ry.value
    const depth = (Math.sin(a) + 1) / 2
    return {
      ...item,
      tone: toneOf(item.value),
      x: x * cos - y * sin,
      y: x * sin + y * cos,
      scale: 0.86 + depth * 0.26,
      opacity: 0.7 + depth * 0.3,
      z: Math.round(depth * 100)
    }
  })
})

const tick = (now: number) => {
  const dt = last ? Math.min((now - last) / 1000, 0.1) : 0
  last = now
  if (!dragFrom) {
    const speed = hovered.value ? 0.2 : 1
    angle.value += (dt / props.duration) * Math.PI * 2 * speed
  }
  raf = requestAnimationFrame(tick)
}

const boot = () => {
  if (reduced || raf) return
  last = 0
  raf = requestAnimationFrame(tick)
}

onMounted(() => {
  boot()
  if (rootEl.value) {
    hostW.value = rootEl.value.clientWidth
    if (typeof ResizeObserver !== 'undefined') {
      ro = new ResizeObserver((entries) => {
        hostW.value = entries[entries.length - 1].contentRect.width
      })
      ro.observe(rootEl.value)
    }
  }
})
onBeforeUnmount(() => {
  if (raf) cancelAnimationFrame(raf)
  raf = 0
  ro?.disconnect()
  ro = null
})

const onDown = (e: PointerEvent) => {
  dragFrom = { x: e.clientX, angle: angle.value }
  ;(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId)
  boot()
}

const onMove = (e: PointerEvent) => {
  if (!dragFrom) return
  angle.value = dragFrom.angle + (e.clientX - dragFrom.x) * 0.006
}

const onUp = () => {
  dragFrom = null
}

const boxStyle = computed(() => ({
  height: `${ry.value * 2 + 92}px`,
  '--rx': `${rx.value}px`,
  '--ry': `${ry.value}px`,
  '--tilt': `${props.tilt}deg`
}))
</script>

<template>
  <div
    ref="rootEl"
    class="orbit"
    :style="boxStyle"
    @pointerenter="hovered = true"
    @pointerleave="hovered = false"
    @pointerdown="onDown"
    @pointermove="onMove"
    @pointerup="onUp"
    @pointercancel="onUp"
  >
    <span class="orbit__track" aria-hidden="true" />
    <div
      v-for="(p, i) in points"
      :key="`${p.label}-${i}`"
      class="orbit__item"
      :class="`orbit__item--${p.tone}`"
      :style="{
        transform: `translate3d(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px, 0) scale(${p.scale.toFixed(3)})`,
        opacity: p.opacity,
        zIndex: p.z
      }"
    >
      <span class="orbit__name">{{ p.label }}</span>
      <span class="orbit__val">{{ p.value }}<em>%</em></span>
    </div>
  </div>
</template>

<style scoped>
.orbit {
  position: relative;
  width: 100%;
  cursor: grab;
  user-select: none;
  -webkit-user-select: none;
  touch-action: pan-y;
}

.orbit:active {
  cursor: grabbing;
}

.orbit__track {
  position: absolute;
  left: 50%;
  top: 50%;
  width: calc(var(--rx) * 2);
  height: calc(var(--ry) * 2);
  margin-left: calc(var(--rx) * -1);
  margin-top: calc(var(--ry) * -1);
  border: 1px dashed var(--border-hairline);
  border-radius: 50%;
  transform: rotate(var(--tilt));
  pointer-events: none;
}

.orbit__item {
  position: absolute;
  left: 50%;
  top: 50%;
  width: 84px;
  height: 42px;
  margin: -21px 0 0 -42px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  background: var(--bg-surface, #fff);
  border: 1px solid var(--border-hairline);
  border-radius: 3px;
  box-shadow: 0 1px 2px rgba(23, 24, 26, 0.05);
  will-change: transform, opacity;
}

.orbit__name {
  font-size: 9px;
  letter-spacing: 0.04em;
  color: var(--ink-muted);
  white-space: nowrap;
}

.orbit__val {
  font-size: 13px;
  font-weight: 600;
  line-height: 1;
  font-variant-numeric: tabular-nums;
  color: var(--ink-primary);
}

.orbit__val em {
  font-style: normal;
  font-size: 8.5px;
  margin-left: 1px;
  color: var(--ink-subtle);
}

.orbit__item--danger .orbit__val {
  color: var(--vermilion);
}

.orbit__item--warn .orbit__val {
  color: var(--amber);
}
</style>
