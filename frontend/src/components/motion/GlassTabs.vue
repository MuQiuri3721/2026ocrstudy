<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

export interface GlassTabOption {
  value: string
  label: string
  badge?: string | number
}

const props = defineProps<{
  modelValue: string
  options: GlassTabOption[]
  size?: 'sm' | 'md'
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

const trackRef = ref<HTMLElement | null>(null)
const btnRefs = ref<HTMLElement[]>([])
const lensStyle = ref({ width: '0px', transform: 'translateX(0px)', opacity: 0 })
const isMoving = ref(false)
let moveTimer: number | null = null
let ro: ResizeObserver | null = null

function updateLens(animate = true) {
  const idx = props.options.findIndex((o) => o.value === props.modelValue)
  const el = btnRefs.value[idx]
  if (!el || !trackRef.value) return
  if (animate) {
    isMoving.value = true
    if (moveTimer) window.clearTimeout(moveTimer)
    moveTimer = window.setTimeout(() => {
      isMoving.value = false
    }, 340)
  }
  lensStyle.value = {
    width: `${el.offsetWidth}px`,
    transform: `translateX(${el.offsetLeft}px)`,
    opacity: 1
  }
}

let rafId: number | null = null
let settleTimer: number | null = null

function scheduleLensMeasure(animate = false) {
  if (rafId !== null) cancelAnimationFrame(rafId)
  rafId = requestAnimationFrame(() => {
    rafId = null
    updateLens(animate)
  })
}

watch(
  () => [props.modelValue, props.options.map((o) => `${o.value}:${o.label}:${o.badge ?? ''}`).join('|')],
  async () => {
    await nextTick()
    updateLens(true)
    scheduleLensMeasure(false)
  }
)

onMounted(async () => {
  await nextTick()
  updateLens(false)
  scheduleLensMeasure(false)
  settleTimer = window.setTimeout(() => {
    settleTimer = null
    updateLens(false)
  }, 380)
  if (typeof document !== 'undefined' && document.fonts?.ready) {
    void document.fonts.ready.then(() => updateLens(false))
  }
  if (trackRef.value && typeof ResizeObserver !== 'undefined') {
    ro = new ResizeObserver(() => updateLens(false))
    ro.observe(trackRef.value)
    for (const btn of btnRefs.value) {
      if (btn) ro.observe(btn)
    }
  }
})

function onKeydown(e: KeyboardEvent) {
  if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return
  const idx = props.options.findIndex((o) => o.value === props.modelValue)
  if (idx < 0 || !props.options.length) return
  e.preventDefault()
  const nextIdx = (idx + (e.key === 'ArrowRight' ? 1 : -1) + props.options.length) % props.options.length
  emit('update:modelValue', props.options[nextIdx].value)
  btnRefs.value[nextIdx]?.focus()
}

onBeforeUnmount(() => {
  if (moveTimer) window.clearTimeout(moveTimer)
  if (settleTimer) window.clearTimeout(settleTimer)
  if (rafId !== null) cancelAnimationFrame(rafId)
  ro?.disconnect()
})
</script>

<template>
  <div
    ref="trackRef"
    class="glass-tabs"
    :class="size === 'sm' ? 'glass-tabs--sm' : ''"
    role="tablist"
    @keydown="onKeydown"
  >
    <span
      class="glass-tabs__lens"
      :class="{ 'glass-tabs__lens--moving': isMoving }"
      :style="lensStyle"
      aria-hidden="true"
    />
    <button
      v-for="(opt, idx) in options"
      :key="opt.value"
      :ref="(el) => { if (el) btnRefs[idx] = el as HTMLElement }"
      type="button"
      role="tab"
      :aria-selected="modelValue === opt.value"
      class="glass-tabs__btn"
      :class="{ 'is-active': modelValue === opt.value }"
      @click="emit('update:modelValue', opt.value)"
    >
      <span class="glass-tabs__label">{{ opt.label }}</span>
      <span v-if="opt.badge !== undefined && opt.badge !== ''" class="glass-tabs__badge num-tabular">
        {{ opt.badge }}
      </span>
    </button>
  </div>
</template>

<style scoped>
.glass-tabs {
  position: relative;
  display: inline-flex;
  align-items: center;
  max-width: 100%;
  overflow-x: auto;
  scrollbar-width: none;
  padding: 3px;
  border-radius: 11px;
  background: rgba(16, 26, 39, 0.82);
  border: 1px solid rgba(56, 86, 118, 0.55);
  box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.28);
  gap: 2px;
  user-select: none;
}

.glass-tabs::-webkit-scrollbar {
  display: none;
}

.glass-tabs__lens {
  position: absolute;
  top: 3px;
  left: 0;
  bottom: 3px;
  border-radius: 8px;
  background: linear-gradient(
    180deg,
    rgba(75, 163, 227, 0.26) 0%,
    rgba(56, 134, 196, 0.16) 100%
  );
  border: 1px solid rgba(112, 194, 248, 0.45);
  box-shadow:
    inset 0 1px 0 rgba(206, 236, 255, 0.35),
    0 2px 10px rgba(30, 108, 172, 0.25);
  transition:
    transform 0.34s cubic-bezier(0.22, 1, 0.36, 1),
    width 0.34s cubic-bezier(0.22, 1, 0.36, 1),
    opacity 0.2s ease,
    box-shadow 0.25s ease;
  pointer-events: none;
  z-index: 0;
}

.glass-tabs__lens--moving {
  box-shadow:
    inset 0 1px 0 rgba(226, 244, 255, 0.52),
    0 0 16px rgba(75, 163, 227, 0.42);
}

.glass-tabs__btn {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 13px;
  border: none;
  background: transparent;
  color: var(--ink-muted, #93acc6);
  font-size: 12.5px;
  font-weight: 500;
  border-radius: 8px;
  cursor: pointer;
  white-space: nowrap;
  transition: color 0.2s ease, transform 0.18s ease;
}

.glass-tabs--sm .glass-tabs__btn {
  padding: 4px 10px;
  font-size: 12px;
}

.glass-tabs__btn:hover:not(.is-active) {
  color: var(--ink-secondary, #c8daec);
}

.glass-tabs__btn.is-active {
  color: #eef6ff;
  font-weight: 600;
  text-shadow: 0 0 12px rgba(75, 163, 227, 0.32);
}

.glass-tabs__badge {
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 99px;
  background: rgba(75, 163, 227, 0.16);
  color: #8ccbf5;
  border: 1px solid rgba(75, 163, 227, 0.25);
}

.glass-tabs__btn.is-active .glass-tabs__badge {
  background: rgba(75, 163, 227, 0.28);
  color: #dff2ff;
}
</style>
