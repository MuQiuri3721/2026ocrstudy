<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

/**
 * ScrollVelocity — Vue 版（移植自 React Bits，零依赖）
 * 去掉 motion 弹簧/滚动速度联动，保留：交错方向、边缘渐隐、悬停暂停、可拖拽。
 */
const props = withDefaults(
  defineProps<{
    texts?: string[]
    velocity?: number
    fontSize?: number
    fontWeight?: number | string
    color?: string
    separator?: string
    fadeEdges?: boolean
    pauseOnHover?: boolean
    outlineAlternate?: boolean
    numCopies?: number
    draggable?: boolean
  }>(),
  {
    texts: () => [],
    velocity: 90,
    fontSize: 15,
    fontWeight: 500,
    color: '',
    separator: '·',
    fadeEdges: true,
    pauseOnHover: true,
    outlineAlternate: false,
    numCopies: 4,
    draggable: false
  }
)

const rows = ref<HTMLElement[]>([])
const offsets = ref<number[]>([])
const widths = ref<number[]>([])
const hovered = ref(false)

const dirs = () => props.texts.map((_, i) => (i % 2 ? -1 : 1))

let raf = 0
let last = 0
const dragState = { active: false, x: 0, moved: 0 }

const measure = () => {
  widths.value = rows.value.map((el) => {
    const first = el?.querySelector<HTMLElement>('.sv__item')
    return first ? first.getBoundingClientRect().width : 0
  })
}

const wrap = (v: number, w: number) => {
  if (!w) return 0
  const r = ((v % w) + w) % w
  return r - w
}

const frame = (now: number) => {
  const dt = last ? Math.min(64, now - last) / 1000 : 1 / 60
  last = now
  const pace = dragState.active || (props.pauseOnHover && hovered.value) ? 0 : 1
  const d = dirs()
  offsets.value = props.texts.map((_, i) => {
    const w = widths.value[i] || 1
    const next = (offsets.value[i] ?? 0) + d[i] * props.velocity * dt * pace
    return wrap(next, w)
  })
  raf = requestAnimationFrame(frame)
}

/** 用 CSS 变量绑定，避免每帧改多个 style 属性 */
const offsetOf = (i: number) => {
  const w = widths.value[i] || 1
  return offsets.value[i] ?? 0
}

const onDown = (e: PointerEvent) => {
  if (!props.draggable || (e.pointerType === 'mouse' && e.button !== 0)) return
  dragState.active = true
  dragState.x = e.clientX
  dragState.moved = 0
  window.addEventListener('pointermove', onMove)
  window.addEventListener('pointerup', onUp)
}

const onMove = (e: PointerEvent) => {
  if (!dragState.active) return
  const dx = e.clientX - dragState.x
  dragState.x = e.clientX
  dragState.moved += Math.abs(dx)
  offsets.value = offsets.value.map((v, i) => wrap(v + dx, widths.value[i] || 1))
}

const onUp = () => {
  dragState.active = false
  window.removeEventListener('pointermove', onMove)
  window.removeEventListener('pointerup', onUp)
}

onMounted(() => {
  measure()
  window.addEventListener('resize', measure)
  raf = requestAnimationFrame(frame)
})

onBeforeUnmount(() => {
  cancelAnimationFrame(raf)
  window.removeEventListener('resize', measure)
  onUp()
})

watch(
  () => props.texts.length,
  () => {
    offsets.value = props.texts.map(() => 0)
    setTimeout(measure, 30)
  }
)
</script>

<template>
  <div
    class="sv"
    :class="{ 'sv--fade': fadeEdges }"
    @pointerenter="hovered = true"
    @pointerleave="hovered = false"
    @pointerdown="onDown"
  >
    <div v-for="(text, i) in texts" :key="i" class="sv__row">
      <div
        :ref="(el) => (rows[i] = el as HTMLElement)"
        class="sv__track"
        :class="{ 'sv__track--outline': outlineAlternate && i % 2 === 1 }"
        :style="{
          transform: `translate3d(${offsetOf(i)}px,0,0)`,
          fontSize: `${fontSize}px`,
          fontWeight,
          color: color || undefined
        }"
      >
        <span v-for="c in numCopies" :key="c" class="sv__item">
          {{ text }}<span class="sv__sep">{{ separator }}</span>
        </span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sv {
  position: relative;
  overflow: hidden;
  user-select: none;
  -webkit-user-select: none;
}

.sv--fade {
  mask-image: linear-gradient(
    to right,
    transparent 0%,
    #000 7%,
    #000 93%,
    transparent 100%
  );
  -webkit-mask-image: linear-gradient(
    to right,
    transparent 0%,
    #000 7%,
    #000 93%,
    transparent 100%
  );
}

.sv__row {
  overflow: hidden;
}

.sv__track {
  display: flex;
  width: max-content;
  white-space: nowrap;
  letter-spacing: 0.01em;
  will-change: transform;
}

.sv__item {
  flex: none;
}

.sv__sep {
  display: inline-block;
  margin: 0 0.85em;
  opacity: 0.42;
}

.sv__track--outline {
  -webkit-text-fill-color: transparent;
  -webkit-text-stroke: max(1px, 0.028em) currentColor;
}
</style>
