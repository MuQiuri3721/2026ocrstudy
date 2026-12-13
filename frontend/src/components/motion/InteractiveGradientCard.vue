<script setup lang="ts">
import { ref } from 'vue'

const cardRef = ref<HTMLElement | null>(null)
const gx = ref('50%')
const gy = ref('35%')
const active = ref(false)

function onMove(e: PointerEvent) {
  if (!cardRef.value) return
  const rect = cardRef.value.getBoundingClientRect()
  gx.value = `${Math.round(e.clientX - rect.left)}px`
  gy.value = `${Math.round(e.clientY - rect.top)}px`
  active.value = true
}

function onLeave() {
  active.value = false
}
</script>

<template>
  <div
    ref="cardRef"
    class="ig-card"
    :class="{ 'ig-card--hover': active }"
    :style="{ '--gx': gx, '--gy': gy }"
    @pointermove="onMove"
    @pointerleave="onLeave"
  >
    <div class="ig-ambient" aria-hidden="true" />
    <div class="ig-spotlight" aria-hidden="true" />
    <div class="ig-content">
      <slot />
    </div>
  </div>
</template>

<style scoped>
.ig-card {
  position: relative;
  overflow: hidden;
  border-radius: 8px;
  border: 1px solid var(--border-hairline);
  background: linear-gradient(150deg, rgba(28, 41, 57, 0.94) 0%, rgba(20, 30, 43, 0.96) 100%);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.ig-card:hover {
  border-color: rgba(75, 163, 227, 0.4);
  box-shadow: 0 8px 26px rgba(4, 10, 20, 0.34);
}

.ig-ambient {
  position: absolute;
  inset: -30%;
  background:
    radial-gradient(circle at 22% 25%, rgba(75, 163, 227, 0.14), transparent 50%),
    radial-gradient(circle at 82% 78%, rgba(61, 165, 153, 0.11), transparent 52%);
  pointer-events: none;
  z-index: 0;
  animation: igDrift 18s ease-in-out infinite alternate;
}

.ig-spotlight {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  opacity: 0;
  transition: opacity 0.28s ease;
  background: radial-gradient(
    260px circle at var(--gx, 50%) var(--gy, 35%),
    rgba(95, 174, 227, 0.13),
    transparent 68%
  );
}

.ig-card--hover .ig-spotlight {
  opacity: 1;
}

.ig-content {
  position: relative;
  z-index: 1;
}

@keyframes igDrift {
  0% {
    transform: translate3d(-2%, -1%, 0);
  }
  100% {
    transform: translate3d(3%, 2%, 0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .ig-ambient {
    animation: none !important;
  }
}
</style>
