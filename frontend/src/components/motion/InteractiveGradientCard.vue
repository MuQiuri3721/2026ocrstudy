<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

const cardRef = ref<HTMLElement | null>(null)
const spotRef = ref<HTMLElement | null>(null)
const active = ref(false)
/* 卡片不在视口内时暂停渐变漂移，回到视口自动继续（视觉上完全一致） */
const inView = ref(true)

let cachedRect: DOMRect | null = null
let rafId = 0
let pendingX = 0
let pendingY = 0
let io: IntersectionObserver | null = null

function onEnter() {
  if (cardRef.value) {
    cachedRect = cardRef.value.getBoundingClientRect()
  }
  active.value = true
}

function onMove(e: PointerEvent) {
  if (!cachedRect && cardRef.value) {
    cachedRect = cardRef.value.getBoundingClientRect()
  }
  if (!cachedRect) return
  pendingX = e.clientX - cachedRect.left
  pendingY = e.clientY - cachedRect.top
  if (!rafId) {
    rafId = window.requestAnimationFrame(() => {
      rafId = 0
      if (spotRef.value) {
        spotRef.value.style.transform = `translate3d(${pendingX - 140}px, ${pendingY - 140}px, 0)`
      }
    })
  }
}

function onLeave() {
  active.value = false
  cachedRect = null
  if (rafId) {
    window.cancelAnimationFrame(rafId)
    rafId = 0
  }
}

onMounted(() => {
  if (!cardRef.value || typeof IntersectionObserver === 'undefined') return
  io = new IntersectionObserver(
    (entries) => {
      inView.value = entries[0]?.isIntersecting ?? true
    },
    { rootMargin: '160px' }
  )
  io.observe(cardRef.value)
})

onBeforeUnmount(() => {
  if (rafId) window.cancelAnimationFrame(rafId)
  io?.disconnect()
})
</script>

<template>
  <div
    ref="cardRef"
    class="ig-card"
    :class="{ 'ig-card--hover': active, 'ig-card--idle': !inView }"
    @pointerenter="onEnter"
    @pointermove.passive="onMove"
    @pointerleave="onLeave"
  >
    <div class="ig-ambient" aria-hidden="true" />
    <div ref="spotRef" class="ig-spotlight" aria-hidden="true" />
    <div class="ig-content">
      <slot />
    </div>
  </div>
</template>

<style scoped>
.ig-card {
  position: relative;
  overflow: hidden;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  box-sizing: border-box;
  border-radius: 10px;
  border: 1px solid var(--border-hairline);
  background: linear-gradient(150deg, rgba(28, 41, 57, 0.94) 0%, rgba(20, 30, 43, 0.96) 100%);
  contain: layout style paint;
  transition: border-color 0.2s ease;
}

.ig-card:hover {
  border-color: rgba(75, 163, 227, 0.42);
}

.ig-ambient {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(circle at 20% 22%, rgba(75, 163, 227, 0.13), transparent 48%),
    radial-gradient(circle at 82% 80%, rgba(61, 165, 153, 0.1), transparent 50%);
  pointer-events: none;
  z-index: 0;
}

.ig-content {
  position: relative;
  z-index: 1;
  min-width: 0;
  max-width: 100%;
  overflow-x: hidden;
}
</style>
