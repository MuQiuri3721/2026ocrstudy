<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useCanvasVisibility } from '@/composables/useCanvasVisibility'

const props = withDefaults(
  defineProps<{
    size?: number
    grid?: number
  }>(),
  {
    size: 56,
    grid: 12
  }
)

const canvasRef = ref<HTMLCanvasElement | null>(null)
let rafId = 0
let scheduleFn: (() => void) | null = null
const { isVisible } = useCanvasVisibility(canvasRef, () => scheduleFn?.())

onMounted(() => {
  const canvas = canvasRef.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  const dpr = Math.min(window.devicePixelRatio || 1, 1.5)
  const w = props.size
  const h = props.size
  canvas.width = Math.round(w * dpr)
  canvas.height = Math.round(h * dpr)
  ctx.scale(dpr, dpr)

  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const n = props.grid
  const pad = 4
  const step = (w - pad * 2) / Math.max(1, n - 1)
  let t = 0
  let lastDraw = 0

  const render = (now = 0) => {
    rafId = 0
    if (!isVisible.value) return
    if (now && now - lastDraw < 33) {
      rafId = requestAnimationFrame(render)
      return
    }
    lastDraw = now
    ctx.clearRect(0, 0, w, h)

    // Two smoothly orbiting focal hotspots
    const f1x = w * 0.5 + Math.cos(t * 1.15) * (w * 0.28)
    const f1y = h * 0.5 + Math.sin(t * 0.92) * (h * 0.28)
    const f2x = w * 0.5 + Math.cos(-t * 0.85 + 2.1) * (w * 0.26)
    const f2y = h * 0.5 + Math.sin(-t * 1.1 + 1.2) * (h * 0.26)

    for (let row = 0; row < n; row++) {
      for (let col = 0; col < n; col++) {
        const x = pad + col * step
        const y = pad + row * step
        const d1 = Math.hypot(x - f1x, y - f1y)
        const d2 = Math.hypot(x - f2x, y - f2y)

        const w1 = Math.max(0, 1 - d1 / (w * 0.48))
        const w2 = Math.max(0, 1 - d2 / (w * 0.45))
        const energy = Math.min(1, w1 * 0.95 + w2 * 0.85)

        const radius = (0.75 + energy * 1.15) * (w / 56)
        ctx.globalAlpha = 0.16 + energy * 0.84
        ctx.fillStyle = w2 > w1 ? '#2DD4BF' : '#38BDF8'
        ctx.beginPath()
        ctx.arc(x, y, Math.max(0.65, radius), 0, Math.PI * 2)
        ctx.fill()
      }
    }
    ctx.globalAlpha = 1

    if (!reducedMotion && isVisible.value) {
      t += 0.042
      rafId = requestAnimationFrame(render)
    }
  }

  scheduleFn = () => {
    if (!rafId && !reducedMotion) rafId = requestAnimationFrame(render)
  }

  render(0)
})

onBeforeUnmount(() => {
  if (rafId) cancelAnimationFrame(rafId)
})
</script>

<template>
  <canvas
    ref="canvasRef"
    class="dot-grid-loader"
    :style="{ width: `${size}px`, height: `${size}px` }"
    aria-hidden="true"
  />
</template>

<style scoped>
.dot-grid-loader {
  display: block;
  flex-shrink: 0;
}
</style>
