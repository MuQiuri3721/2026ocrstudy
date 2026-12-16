<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { reduceMotion, useScrollResume } from '@/composables/useMotion'

export interface OrbitItem {
  id?: string
  label: string
  value: number
  sub?: string
}

const props = withDefaults(
  defineProps<{
    items: OrbitItem[]
    radiusX?: number
    radiusY?: number
    duration?: number
    tilt?: number
    active?: boolean
  }>(),
  { radiusX: 168, radiusY: 60, duration: 48, tilt: -7, active: true }
)

const emit = defineEmits<{
  (e: 'select', item: OrbitItem): void
}>()

const angle = ref(0)
const hovered = ref(false)
const hoveredItem = ref<OrbitItem | null>(null)
const hostW = ref(0)
const rootEl = ref<HTMLElement | null>(null)
let ro: ResizeObserver | null = null

let raf = 0
let last = 0
let dragFrom: { x: number; angle: number } | null = null
let dragDist = 0

const toneOf = (v: number) => (v < 50 ? 'danger' : v < 70 ? 'warn' : 'ok')

const rx = computed(() => {
  if (!hostW.value) return props.radiusX
  return Math.min(props.radiusX, Math.max(125, (hostW.value - 118) / 2))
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
      scale: 0.84 + depth * 0.28,
      opacity: 0.62 + depth * 0.38,
      z: Math.round(depth * 100)
    }
  })
})

function shouldRun() {
  if (!props.active || reduceMotion()) return false
  if (typeof document !== 'undefined') {
    if (document.hidden) return false
    if (document.documentElement.classList.contains('is-scrolling')) return false
  }
  return true
}

const tick = (now: number) => {
  const dt = last ? Math.min((now - last) / 1000, 0.1) : 0
  last = now
  if (!dragFrom) {
    const speed = hovered.value ? 0.18 : 1
    angle.value += (dt / props.duration) * Math.PI * 2 * speed
  }
  if (shouldRun()) {
    raf = requestAnimationFrame(tick)
  } else {
    raf = 0
  }
}

const boot = () => {
  if (!shouldRun() || raf) return
  last = 0
  raf = requestAnimationFrame(tick)
}

// 滚动期间主动停摆，停滚后叫醒，避免轨道图停在最后一帧
useScrollResume(boot)

watch(
  () => props.active,
  (isActive) => {
    if (isActive) boot()
    else if (raf) {
      cancelAnimationFrame(raf)
      raf = 0
    }
  }
)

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
  dragDist = 0
  ;(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId)
  boot()
}

const onMove = (e: PointerEvent) => {
  if (!dragFrom) return
  const dx = e.clientX - dragFrom.x
  dragDist = Math.abs(dx)
  angle.value = dragFrom.angle + dx * 0.006
}

const onUp = () => {
  dragFrom = null
}

function onCardClick(item: OrbitItem) {
  if (dragDist > 5) return
  emit('select', item)
}

const boxStyle = computed(() => ({
  height: `${ry.value * 2 + 108}px`,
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
    @pointerleave="hovered = false; hoveredItem = null"
    @pointerdown="onDown"
    @pointermove="onMove"
    @pointerup="onUp"
    @pointercancel="onUp"
  >
    <span class="orbit__track" aria-hidden="true" />
    <span class="orbit__track orbit__track--inner" aria-hidden="true" />

    <div class="orbit__hub">
      <template v-if="hoveredItem">
        <span class="hub-tag">FOCUS</span>
        <strong class="hub-name">{{ hoveredItem.label }}</strong>
        <span class="hub-val num-tabular">{{ Math.round(hoveredItem.value) }}%</span>
      </template>
      <template v-else>
        <span class="hub-tag">ORBIT·3D</span>
        <strong class="hub-name">{{ items.length }} 章节星环</strong>
        <span class="hub-sub">拖拽旋转 · 点击聚焦</span>
      </template>
    </div>

    <button
      v-for="(p, i) in points"
      :key="`${p.label}-${i}`"
      type="button"
      class="orbit__item"
      :class="`orbit__item--${p.tone}`"
      :data-spark="p.tone === 'danger' ? 'vermilion' : undefined"
      :style="{
        transform: `translate3d(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px, 0) scale(${p.scale.toFixed(3)})`,
        opacity: p.opacity,
        zIndex: p.z
      }"
      @pointerenter="hoveredItem = p"
      @pointerleave="hoveredItem = null"
      @click.stop="onCardClick(p)"
    >
      <span class="orbit__bar" />
      <span class="orbit__name">{{ p.label }}</span>
      <span class="orbit__val num-tabular">{{ Math.round(p.value) }}<em>%</em></span>
    </button>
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
  overflow: hidden;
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
  border: 1px dashed rgba(56, 189, 248, 0.28);
  border-radius: 50%;
  transform: rotate(var(--tilt));
  pointer-events: none;
}

.orbit__track--inner {
  width: calc(var(--rx) * 1.15);
  height: calc(var(--ry) * 1.15);
  margin-left: calc(var(--rx) * -0.575);
  margin-top: calc(var(--ry) * -0.575);
  border-style: solid;
  border-color: rgba(56, 189, 248, 0.12);
}

.orbit__hub {
  position: absolute;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  text-align: center;
  pointer-events: none;
  z-index: 20;
}

.hub-tag {
  font-family: var(--font-mono);
  font-size: 9px;
  letter-spacing: 0.1em;
  color: #38bdf8;
}

.hub-name {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-primary);
  max-width: 110px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hub-val {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  color: #7dd3fc;
}

.hub-sub {
  font-size: 10px;
  color: var(--ink-subtle);
}

.orbit__item {
  position: absolute;
  left: 50%;
  top: 50%;
  width: 96px;
  height: 46px;
  margin: -23px 0 0 -48px;
  padding: 5px 7px 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  background: rgba(18, 29, 43, 0.92);
  border: 1px solid rgba(56, 189, 248, 0.24);
  border-radius: 6px;
  box-shadow: 0 6px 16px rgba(4, 10, 18, 0.45);
  cursor: pointer;
  font-family: var(--font-sans);
  overflow: hidden;
  will-change: transform, opacity;
  transition: border-color 0.16s ease, box-shadow 0.16s ease;
}

.orbit__item:hover {
  border-color: rgba(56, 189, 248, 0.72);
  box-shadow: 0 8px 20px rgba(4, 10, 18, 0.65), 0 0 12px rgba(56, 189, 248, 0.22);
}

.orbit__bar {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: #38bdf8;
}

.orbit__item--danger {
  border-color: rgba(244, 63, 94, 0.36);
}

.orbit__item--danger .orbit__bar {
  background: #f43f5e;
}

.orbit__item--warn .orbit__bar {
  background: #f5b731;
}

.orbit__name {
  font-size: 10px;
  color: var(--ink-secondary);
  white-space: nowrap;
  max-width: 82px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.orbit__val {
  font-size: 13px;
  font-weight: 700;
  line-height: 1;
  color: #7dd3fc;
}

.orbit__val em {
  font-style: normal;
  font-size: 9px;
  margin-left: 1px;
  color: var(--ink-subtle);
}

.orbit__item--danger .orbit__val {
  color: #fda4af;
}

.orbit__item--warn .orbit__val {
  color: #fcd34d;
}
</style>
