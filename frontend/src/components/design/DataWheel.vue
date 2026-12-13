<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

export interface WheelItem {
  label: string
  value: number
  note?: string
}

const props = withDefaults(
  defineProps<{
    items: WheelItem[]
    radius?: number
    auto?: number
  }>(),
  { radius: 210, auto: 4200 }
)

const ACCENT = ['#E8433B', '#7C5CFF', '#E8D44D', '#4FC3A1', '#F3EFE6', '#E8433B']

const active = ref(0)
const drag = ref(0)
const hovered = ref(false)
const count = computed(() => Math.max(props.items.length, 1))
const step = computed(() => 360 / count.value)
const rotation = computed(() => -active.value * step.value + drag.value)

const accentOf = (i: number) => ACCENT[i % ACCENT.length]

const distanceOf = (i: number) => {
  const raw = Math.abs(i - active.value)
  return Math.min(raw, count.value - raw)
}

const itemStyle = (i: number) => {
  const d = distanceOf(i)
  const depth = Math.max(0, 1 - d / (count.value / 2))
  return {
    transform: `rotateY(${i * step.value}deg) translateZ(${props.radius}px)`,
    opacity: String(d === 0 ? 1 : Math.max(0.28, 0.78 - d * 0.14)),
    filter: d === 0 ? 'none' : `blur(${Math.min(d, 2) * 0.4}px)`
  }
}

const go = (delta: number) => {
  active.value = (active.value + delta + count.value) % count.value
}

const onWheel = (e: WheelEvent) => {
  e.preventDefault()
  if (Math.abs(e.deltaY) < 8 && Math.abs(e.deltaX) < 8) return
  go((e.deltaY || e.deltaX) > 0 ? 1 : -1)
}

let pointerStart: number | null = null
const onDown = (e: PointerEvent) => {
  pointerStart = e.clientX
  drag.value = 0
}
const onMove = (e: PointerEvent) => {
  if (pointerStart === null) return
  drag.value = ((e.clientX - pointerStart) / 6) * -1
}
const onUp = () => {
  if (pointerStart === null) return
  const shift = Math.round(drag.value / step.value)
  active.value = (active.value + shift + count.value) % count.value
  drag.value = 0
  pointerStart = null
}

let timer = 0
const startAuto = () => {
  stopAuto()
  if (!props.auto) return
  timer = window.setInterval(() => {
    if (!hovered.value && pointerStart === null) go(1)
  }, props.auto)
}
const stopAuto = () => {
  if (timer) window.clearInterval(timer)
  timer = 0
}

onMounted(startAuto)
onBeforeUnmount(stopAuto)
</script>

<template>
  <div
    class="wheel"
    @wheel="onWheel"
    @pointerenter="hovered = true"
    @pointerleave="hovered = false; onUp()"
    @pointerdown="onDown"
    @pointermove="onMove"
    @pointerup="onUp"
  >
    <div class="wheel__stage" :style="{ transform: `rotateY(${rotation}deg)` }">
      <button
        v-for="(item, i) in props.items"
        :key="item.label + i"
        type="button"
        class="wheel__item"
        :class="{ 'is-active': i === active }"
        :style="itemStyle(i)"
        :tabindex="i === active ? 0 : -1"
        @click="active = i"
      >
        <span class="wheel__name">{{ item.label }}</span>
        <span class="wheel__val" :style="{ color: i === active ? accentOf(i) : undefined }">
          {{ Math.round(item.value * 100) }}<em>%</em>
        </span>
        <span class="wheel__bar">
          <i :style="{ width: `${Math.max(item.value * 100, 3)}%`, background: accentOf(i) }" />
        </span>
        <span v-if="item.note" class="wheel__note">{{ item.note }}</span>
      </button>
    </div>

    <div class="wheel__foot">
      <button type="button" class="wheel__arrow" aria-label="上一个" @click="go(-1)">←</button>
      <span class="wheel__idx">{{ String(active + 1).padStart(2, '0') }} / {{ String(count).padStart(2, '0') }}</span>
      <button type="button" class="wheel__arrow" aria-label="下一个" @click="go(1)">→</button>
    </div>
  </div>
</template>

<style scoped>
.wheel {
  position: relative;
  width: 100%;
  height: 252px;
  perspective: 1200px;
  user-select: none;
  touch-action: pan-y;
  cursor: grab;
}

.wheel:active {
  cursor: grabbing;
}

.wheel__stage {
  position: absolute;
  inset: 0;
  transform-style: preserve-3d;
  transition: transform 0.9s cubic-bezier(0.22, 1, 0.36, 1);
}

.wheel__item {
  position: absolute;
  left: 50%;
  top: 50%;
  width: 240px;
  margin-left: -120px;
  margin-top: -86px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 0 6px;
  border: 0;
  background: none;
  text-align: center;
  color: inherit;
  font-family: inherit;
  backface-visibility: hidden;
  transition:
    opacity 0.5s ease,
    filter 0.5s ease;
}

.wheel__name {
  font-size: 12px;
  letter-spacing: 0.04em;
  color: #8e8a83;
}

.wheel__val {
  font-family: var(--font-serif);
  font-size: 54px;
  line-height: 1;
  letter-spacing: -0.04em;
  color: #f3efe6;
  font-variant-numeric: tabular-nums;
}

.wheel__val em {
  font-style: normal;
  font-size: 16px;
  margin-left: 2px;
  color: #8e8a83;
}

.wheel__bar {
  display: block;
  width: 100%;
  height: 3px;
  background: rgba(243, 239, 230, 0.12);
  overflow: hidden;
}

.wheel__bar i {
  display: block;
  height: 100%;
  transition: width 0.7s cubic-bezier(0.22, 1, 0.36, 1);
}

.wheel__note {
  font-size: 10.5px;
  color: #6f6b66;
}

.wheel__item.is-active .wheel__name {
  color: #f3efe6;
}

.wheel__foot {
  position: absolute;
  left: 50%;
  bottom: 0;
  transform: translateX(-50%);
  display: flex;
  align-items: center;
  gap: 14px;
}

.wheel__arrow {
  border: 0;
  background: none;
  color: #6f6b66;
  font-size: 15px;
  cursor: pointer;
  padding: 4px 6px;
  transition: color 0.25s ease;
}

.wheel__arrow:hover {
  color: #f3efe6;
}

.wheel__idx {
  font-size: 10.5px;
  letter-spacing: 0.14em;
  color: #6f6b66;
  font-variant-numeric: tabular-nums;
}

@media (max-width: 900px) {
  .wheel {
    height: 250px;
  }

  .wheel__val {
    font-size: 40px;
  }
}
</style>
