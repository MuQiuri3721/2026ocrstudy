<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

export interface DeckSlide {
  key: string
  label: string
  accent: string
}

const props = withDefaults(
  defineProps<{
    slides: DeckSlide[]
    /** 相邻两张的重叠间距比例（1 = 完全并排，0.62 = 明显重叠扇形） */
    overlap?: number
  }>(),
  { overlap: 0.66 }
)

const el = ref<HTMLElement | null>(null)
const pos = ref(0)
const plateW = ref(900)

const count = computed(() => props.slides.length)
const activeIndex = computed(() => Math.min(count.value - 1, Math.max(0, Math.round(pos.value))))
const activeSlide = computed(() => props.slides[activeIndex.value])

const clamp = (v: number) => Math.min(count.value - 1, Math.max(0, v))

const plateStyle = (i: number) => {
  const rel = i - pos.value
  const dist = Math.abs(rel)
  if (dist > 2.35) {
    return { transform: 'translate(-50%, -50%) translateX(120%)', opacity: '0', pointerEvents: 'none' as const }
  }
  const spacing = plateW.value * props.overlap
  return {
    transform: `translate(-50%, -50%) translateX(${(rel * spacing).toFixed(1)}px) translateZ(${(-dist * 150).toFixed(0)}px) rotateY(${(rel * -13).toFixed(2)}deg) scale(${(1 - dist * 0.055).toFixed(3)})`,
    filter: `brightness(${(1 - dist * 0.22).toFixed(3)}) blur(${(dist * 1.6).toFixed(1)}px)`,
    opacity: String(Math.max(0, 1 - dist * 0.3)),
    zIndex: String(100 - Math.round(dist * 10)),
    pointerEvents: (dist > 1.4 ? 'none' : 'auto') as 'auto' | 'none'
  }
}

/* ---------- 交互：滚轮 / 拖拽 / 方向键 / 点击定位 ---------- */
const lockUntil = ref(0)
const go = (target: number) => {
  pos.value = clamp(target)
}

const onWheel = (e: WheelEvent) => {
  const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY
  if (Math.abs(d) < 6) return
  const now = performance.now()
  if (now < lockUntil.value) return
  lockUntil.value = now + 420
  go(Math.round(pos.value) + Math.sign(d))
}

let dragFromX = 0
let dragFromPos = 0
let dragging = false
const onDown = (e: PointerEvent) => {
  if (e.button > 0) return
  dragging = true
  dragFromX = e.clientX
  dragFromPos = pos.value
  ;(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId)
}
const onMove = (e: PointerEvent) => {
  if (!dragging) return
  const dx = e.clientX - dragFromX
  if (Math.abs(dx) < 4) return
  const step = plateW.value * props.overlap
  pos.value = Math.min(count.value - 1 + 0.4, Math.max(-0.4, dragFromPos - dx / step))
}
const onUp = () => {
  if (!dragging) return
  dragging = false
  go(Math.round(pos.value))
}

const onKey = (e: KeyboardEvent) => {
  if (e.key === 'ArrowRight') {
    e.preventDefault()
    go(Math.round(pos.value) + 1)
  } else if (e.key === 'ArrowLeft') {
    e.preventDefault()
    go(Math.round(pos.value) - 1)
  }
}

let ro: ResizeObserver | null = null
const measure = () => {
  const w = el.value?.clientWidth || 1200
  plateW.value = Math.min(w * 0.72, 940)
}
onMounted(() => {
  measure()
  ro = new ResizeObserver(measure)
  if (el.value) ro.observe(el.value)
  window.addEventListener('keydown', onKey)
})
onBeforeUnmount(() => {
  ro?.disconnect()
  window.removeEventListener('keydown', onKey)
})
</script>

<template>
  <div ref="el" class="bc" @wheel.prevent="onWheel" @pointerdown="onDown" @pointermove="onMove" @pointerup="onUp" @pointercancel="onUp">
    <div class="bc__stage">
      <article
        v-for="(slide, i) in slides"
        :key="slide.key"
        class="bc__plate"
        :class="{ 'is-active': i === activeIndex }"
        :style="plateStyle(i)"
        @click="go(i)"
      >
        <span class="bc__spine" :style="{ background: slide.accent }" aria-hidden="true" />
        <header class="bc__head">
          <span class="bc__kicker" :style="{ color: slide.accent }">{{ slide.label }}</span>
          <span class="bc__no">{{ String(i + 1).padStart(2, '0') }}</span>
        </header>
        <div class="bc__body">
          <slot :name="slide.key" />
        </div>
      </article>
    </div>

    <footer class="bc__foot">
      <button class="bc__nav" type="button" aria-label="上一屏" @click.stop="go(Math.round(pos) - 1)">←</button>
      <span class="bc__counter">
        <b>{{ String(activeIndex + 1).padStart(2, '0') }}</b>
        <i>/</i>
        <span>{{ String(count).padStart(2, '0') }}</span>
      </span>
      <span class="bc__label">{{ activeSlide?.label }}</span>
      <span class="bc__hint">拖拽 / 滚轮 / ← →</span>
      <button class="bc__nav" type="button" aria-label="下一屏" @click.stop="go(Math.round(pos) + 1)">→</button>
    </footer>
  </div>
</template>

<style scoped>
.bc {
  --nv-paper: #f3efe6;
  --nv-muted: #8e8a83;
  --nv-dim: #6f6b66;
  --nv-ver: #e8433b;
  --nv-vio: #7c5cff;
  --nv-acid: #e8d44d;
  --nv-teal: #4fc3a1;
  --plate-bg: #141317;
  position: relative;
  height: min(58vh, 560px);
  margin-top: 14px;
  cursor: grab;
  touch-action: pan-y;
  user-select: none;
  perspective: 1600px;
}

.bc:active {
  cursor: grabbing;
}

.bc__stage {
  position: relative;
  height: 100%;
  transform-style: preserve-3d;
}

.bc__plate {
  position: absolute;
  left: 50%;
  top: 50%;
  width: min(72vw, 940px);
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  background: var(--plate-bg);
  border: 1px solid rgba(243, 239, 230, 0.1);
  border-radius: 2px;
  transform-origin: 50% 50%;
  transition:
    transform 0.62s cubic-bezier(0.22, 1, 0.36, 1),
    filter 0.62s ease,
    opacity 0.5s ease,
    border-color 0.4s ease;
  will-change: transform;
}

.bc__plate.is-active {
  border-color: rgba(243, 239, 230, 0.24);
  box-shadow: 0 40px 80px -50px rgba(0, 0, 0, 0.9);
}

.bc__spine {
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3px;
}

.bc__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  padding: 18px 26px 12px 28px;
  border-bottom: 1px solid rgba(243, 239, 230, 0.1);
}

.bc__kicker {
  font-size: 11px;
  letter-spacing: 0.16em;
  font-weight: 600;
}

.bc__no {
  font-family: var(--font-serif);
  font-size: 12px;
  color: var(--nv-dim);
  letter-spacing: 0.1em;
}

.bc__body {
  flex: 1;
  min-height: 0;
  padding: 20px 28px 24px;
  overflow: hidden;
}

.bc__foot {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px 2px 0;
  font-size: 11.5px;
  color: var(--nv-muted);
}

.bc__nav {
  width: 26px;
  height: 26px;
  border: 1px solid rgba(243, 239, 230, 0.16);
  background: transparent;
  color: var(--nv-paper);
  font-size: 12px;
  line-height: 1;
  cursor: pointer;
  transition: border-color 0.2s ease, color 0.2s ease;
}

.bc__nav:hover {
  border-color: var(--nv-ver, #e8433b);
  color: #e8433b;
}

.bc__counter {
  display: inline-flex;
  align-items: baseline;
  gap: 3px;
  font-variant-numeric: tabular-nums;
}

.bc__counter b {
  font-family: var(--font-serif);
  font-size: 15px;
  color: var(--nv-paper);
  font-weight: 600;
}

.bc__counter i {
  font-style: normal;
  color: var(--nv-dim);
}

.bc__label {
  letter-spacing: 0.06em;
}

.bc__hint {
  margin-left: auto;
  color: var(--nv-dim);
}

@media (max-width: 900px) {
  .bc {
    height: min(70vh, 560px);
  }

  .bc__plate {
    width: 88vw;
  }
}
</style>
