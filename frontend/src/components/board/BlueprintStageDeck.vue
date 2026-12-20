<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'

export interface StageSlide {
  key: string
  code: string
  title: string
  subtitle: string
  tone?: 'cyan' | 'vermilion' | 'teal'
}

const props = defineProps<{
  slides: StageSlide[]
  modelValue: number
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: number): void
}>()

const dragStartX = ref<number | null>(null)
const dragOffset = ref(0)

const activeIdx = computed(() => Math.max(0, Math.min(props.slides.length - 1, props.modelValue)))

function go(idx: number) {
  const clamped = Math.max(0, Math.min(props.slides.length - 1, idx))
  emit('update:modelValue', clamped)
}

function step(delta: number) {
  go(activeIdx.value + delta)
}

function plateStyle(i: number) {
  const rel = i - activeIdx.value + dragOffset.value / 420
  const dist = Math.abs(rel)
  if (dist > 1.75) {
    return {
      transform: `translate3d(${rel > 0 ? '115%' : '-115%'}, 0, -260px) scale(0.76)`,
      opacity: '0',
      zIndex: '0',
      pointerEvents: 'none' as const
    }
  }
  const tx = rel * 76
  const tz = -dist * 150
  const ry = Math.max(-18, Math.min(18, -rel * 15))
  const scale = Math.max(0.84, 1 - dist * 0.1)
  return {
    transform: `translate3d(${tx.toFixed(1)}%, 0, ${tz.toFixed(0)}px) rotateY(${ry.toFixed(2)}deg) scale(${scale.toFixed(3)})`,
    opacity: String(Math.max(0.18, 1 - dist * 0.56)),
    zIndex: String(30 - Math.round(dist * 10)),
    pointerEvents: (dist > 1.2 ? 'none' : 'auto') as 'auto' | 'none'
  }
}

function onStageDown(e: PointerEvent) {
  const target = e.target as HTMLElement | null
  // Don't hijack drag from interactive controls, canvases, or inputs inside active slide
  if (target?.closest('button, input, textarea, select, canvas, .orbit, .core3d, .board-bar-list')) {
    return
  }
  dragStartX.value = e.clientX
  dragOffset.value = 0
}

function onStageMove(e: PointerEvent) {
  if (dragStartX.value === null) return
  dragOffset.value = Math.max(-220, Math.min(220, e.clientX - dragStartX.value))
}

function onStageUp() {
  if (dragStartX.value === null) return
  if (dragOffset.value < -65) step(1)
  else if (dragOffset.value > 65) step(-1)
  dragStartX.value = null
  dragOffset.value = 0
}

function onKeyDown(e: KeyboardEvent) {
  const target = e.target as HTMLElement | null
  const tag = target?.tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target?.isContentEditable) return
  if (document.querySelector('.el-dialog:not([style*="display: none"])')) return
  if (e.key === 'ArrowRight') {
    e.preventDefault()
    step(1)
  } else if (e.key === 'ArrowLeft') {
    e.preventDefault()
    step(-1)
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKeyDown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeyDown)
})
</script>

<template>
  <div class="stage-deck">
    <div class="deck-nav">
      <div class="deck-pills" role="tablist" aria-label="3D 剧场面板切换">
        <button
          v-for="(slide, idx) in slides"
          :key="slide.key"
          type="button"
          role="tab"
          :aria-selected="idx === activeIdx"
          class="deck-pill"
          :class="{ 'is-active': idx === activeIdx, 'is-vermilion': slide.tone === 'vermilion' }"
          :data-spark="slide.tone === 'vermilion' ? 'vermilion' : undefined"
          @click="go(idx)"
        >
          <span class="pill-code num-tabular">{{ slide.code }}</span>
          <span class="pill-title">{{ slide.title }}</span>
        </button>
      </div>

      <div class="deck-arrows">
        <button
          type="button"
          class="arrow-btn"
          :disabled="activeIdx === 0"
          title="上一屏 (←)"
          @click="step(-1)"
        >
          <ChevronLeft :size="15" />
        </button>
        <span class="deck-counter num-tabular">0{{ activeIdx + 1 }} / 0{{ slides.length }}</span>
        <button
          type="button"
          class="arrow-btn"
          :disabled="activeIdx === slides.length - 1"
          title="下一屏 (→)"
          @click="step(1)"
        >
          <ChevronRight :size="15" />
        </button>
      </div>
    </div>

    <div
      class="deck-viewport"
      @pointerdown="onStageDown"
      @pointermove="onStageMove"
      @pointerup="onStageUp"
      @pointercancel="onStageUp"
    >
      <article
        v-for="(slide, idx) in slides"
        :key="slide.key"
        class="deck-plate optical-frame"
        :class="{
          'is-active': idx === activeIdx,
          'is-side': idx !== activeIdx,
          'optical-frame--vermilion': slide.tone === 'vermilion'
        }"
        :style="plateStyle(idx)"
        @click="idx !== activeIdx && go(idx)"
      >
        <header class="plate-head">
          <div>
            <div class="telemetry-tag">{{ slide.code }}</div>
            <h2 class="plate-title">{{ slide.title }}</h2>
          </div>
          <p class="plate-sub">{{ slide.subtitle }}</p>
        </header>

        <div class="plate-body" :class="{ 'is-dimmed': idx !== activeIdx }">
          <slot :name="`slide-${idx}`" />
        </div>
      </article>
    </div>
  </div>
</template>

<style scoped>
.stage-deck {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.deck-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.deck-pills {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.deck-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 11px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: rgba(20, 31, 45, 0.8);
  color: var(--ink-muted);
  font-size: 12px;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease, color 0.16s ease, transform 0.16s ease;
}

.deck-pill:hover {
  border-color: rgba(56, 189, 248, 0.45);
  color: var(--ink-primary);
}

.deck-pill.is-active {
  background: rgba(47, 148, 234, 0.18);
  border-color: rgba(56, 189, 248, 0.62);
  color: #edf5fe;
  box-shadow: 0 0 14px rgba(56, 189, 248, 0.18);
}

.deck-pill.is-active.is-vermilion {
  background: rgba(244, 63, 94, 0.15);
  border-color: rgba(244, 63, 94, 0.58);
  box-shadow: 0 0 14px rgba(244, 63, 94, 0.16);
}

.pill-code {
  font-family: var(--font-mono);
  font-size: 10px;
  color: #38bdf8;
}

.deck-pill.is-vermilion .pill-code {
  color: #fda4af;
}

.pill-title {
  font-weight: 500;
}

.deck-arrows {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.arrow-btn {
  width: 28px;
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-primary);
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease;
}

.arrow-btn:hover:not(:disabled) {
  border-color: rgba(56, 189, 248, 0.55);
  background: rgba(47, 148, 234, 0.15);
}

.arrow-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.deck-counter {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-muted);
}

.deck-viewport {
  position: relative;
  min-height: 590px;
  perspective: 1450px;
  transform-style: preserve-3d;
  overflow: hidden;
  padding: 6px 0 14px;
}

.deck-plate {
  position: absolute;
  top: 6px;
  left: 50%;
  width: min(1040px, 88%);
  margin-left: calc(min(1040px, 88%) / -2);
  height: 572px;
  min-height: 572px;
  display: flex;
  flex-direction: column;
  padding: 16px 20px 18px;
  border-radius: 14px;
  border: 1px solid var(--border-strong);
  background: linear-gradient(175deg, rgba(28, 42, 60, 0.96) 0%, rgba(19, 30, 44, 0.98) 100%);
  box-shadow: 0 22px 48px rgba(4, 10, 18, 0.58);
  transition: transform 0.52s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.4s ease;
  transform-origin: center center;
}

.deck-plate.is-side {
  cursor: pointer;
}

.deck-plate.is-side:hover {
  border-color: rgba(56, 189, 248, 0.55);
}

.plate-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-bottom: 12px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--border-hairline);
}

.plate-title {
  margin: 2px 0 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--ink-primary);
}

.plate-sub {
  margin: 0;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.plate-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding-right: 4px;
}

.plate-body.is-dimmed {
  pointer-events: none;
  opacity: 0.72;
}

@media (max-width: 900px) {
  .deck-viewport {
    min-height: 0;
    perspective: none;
    overflow: visible;
    padding: 0;
  }
  .deck-plate {
    position: relative;
    top: auto;
    left: auto;
    width: 100%;
    margin-left: 0;
    height: auto;
    min-height: 0;
    transform: none !important;
    display: none;
  }
  .deck-plate.is-active {
    display: block;
    opacity: 1 !important;
  }
}
</style>
