<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import inkPaper from '@/assets/ink-paper.svg'

const props = withDefaults(
  defineProps<{
    spot?: number
    holo?: boolean
    ink?: string
  }>(),
  { spot: 220, holo: true, ink: inkPaper }
)

const el = ref<HTMLElement | null>(null)
let raf = 0
let pending = { x: 0.5, y: 0.42 }

const flush = () => {
  raf = 0
  const node = el.value
  if (!node) return
  node.style.setProperty('--mx', `${(pending.x * 100).toFixed(2)}%`)
  node.style.setProperty('--my', `${(pending.y * 100).toFixed(2)}%`)
  node.style.setProperty('--holo-x', `${(pending.x * 260 - 80).toFixed(1)}%`)
}

const onMove = (e: PointerEvent) => {
  const host = e.currentTarget as HTMLElement | null
  if (!host) return
  const r = host.getBoundingClientRect()
  if (!r.width || !r.height) return
  pending = { x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height }
  if (!raf) raf = requestAnimationFrame(flush)
}

onBeforeUnmount(() => {
  if (raf) cancelAnimationFrame(raf)
})
</script>

<template>
  <div
    ref="el"
    class="mcard"
    :class="{ 'mcard--holo': props.holo }"
    :style="{ '--spot': `${props.spot}px`, '--ink-src': `url(${props.ink})` }"
    @pointermove="onMove"
  >
    <span class="mcard__ink" aria-hidden="true" />
    <span class="mcard__holo" aria-hidden="true" />
    <span class="mcard__edge" aria-hidden="true" />
    <div class="mcard__body"><slot /></div>
  </div>
</template>

<style scoped>
.mcard {
  --mx: 50%;
  --my: 42%;
  --holo-x: 50%;
  position: relative;
  isolation: isolate;
  overflow: hidden;
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md, 10px);
  background: var(--bg-surface, #fff);
  transition:
    border-color 0.4s ease,
    box-shadow 0.4s ease;
}

.mcard:hover {
  border-color: rgba(180, 35, 24, 0.22);
  box-shadow: 0 18px 40px -28px rgba(23, 24, 26, 0.5);
}

/* 蒙版层：墨迹只在指针附近被"揭开" */
.mcard__ink {
  position: absolute;
  inset: 0;
  z-index: 0;
  background-image: var(--ink-src);
  background-size: 190% 190%;
  background-position: 50% 46%;
  mix-blend-mode: multiply;
  opacity: 0.5;
  -webkit-mask-image: radial-gradient(
    circle var(--spot) at var(--mx) var(--my),
    #000 0%,
    rgba(0, 0, 0, 0.55) 40%,
    transparent 78%
  );
  mask-image: radial-gradient(
    circle var(--spot) at var(--mx) var(--my),
    #000 0%,
    rgba(0, 0, 0, 0.55) 40%,
    transparent 78%
  );
  transition: opacity 0.5s ease;
  pointer-events: none;
}

.mcard:hover .mcard__ink {
  opacity: 0.92;
}

/* 全息层：极淡的玫瑰/青瓷/砂色带，随指针偏移 */
.mcard__holo {
  position: absolute;
  inset: 0;
  z-index: 1;
  background-image: linear-gradient(
    112deg,
    rgba(255, 255, 255, 0) 14%,
    rgba(240, 176, 166, 0.85) 32%,
    rgba(176, 208, 224, 0.72) 44%,
    rgba(236, 216, 168, 0.8) 56%,
    rgba(255, 255, 255, 0) 78%
  );
  background-size: 220% 220%;
  background-position: var(--holo-x) 50%;
  mix-blend-mode: soft-light;
  opacity: 0.8;
  transition: opacity 0.5s ease;
  pointer-events: none;
}

.mcard:hover .mcard__holo {
  opacity: 1;
}

/* 边缘高光：贴边的一道细亮线 */
.mcard__edge {
  position: absolute;
  inset: 0;
  z-index: 2;
  border-radius: inherit;
  background: linear-gradient(
    150deg,
    rgba(255, 255, 255, 0.9),
    rgba(255, 255, 255, 0) 28%,
    rgba(255, 255, 255, 0) 72%,
    rgba(244, 209, 202, 0.5)
  );
  -webkit-mask:
    linear-gradient(#000, #000) content-box,
    linear-gradient(#000, #000);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
  padding: 1px;
  opacity: 0.6;
  pointer-events: none;
}

.mcard__body {
  position: relative;
  z-index: 3;
  height: 100%;
  display: flex;
  flex-direction: column;
}

@media (prefers-reduced-motion: reduce) {
  .mcard__ink,
  .mcard__holo {
    transition: none;
  }
}
</style>
