<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

const props = withDefaults(
  defineProps<{
    converge?: boolean
    processing?: boolean
  }>(),
  {
    converge: false,
    processing: false
  }
)

const canvasRef = ref<HTMLCanvasElement | null>(null)
let rafId = 0
let ro: ResizeObserver | null = null

interface Grain {
  x: number
  y: number
  ox: number
  oy: number
  vx: number
  vy: number
  r: number
  alpha: number
  color: string
}

const COLORS = ['#4BA3E3', '#3DA599', '#7398C2', '#5FAEE3']

onMounted(() => {
  const canvas = canvasRef.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  let w = 0
  let h = 0
  const grains: Grain[] = []

  const resize = () => {
    const rect = canvas.getBoundingClientRect()
    const dpr = Math.min(window.devicePixelRatio || 1, 2)
    w = Math.max(100, rect.width)
    h = Math.max(80, rect.height)
    canvas.width = Math.round(w * dpr)
    canvas.height = Math.round(h * dpr)
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

    if (!grains.length) {
      for (let i = 0; i < 58; i++) {
        const rx = Math.random() * w
        const ry = Math.random() * h
        grains.push({
          x: rx,
          y: ry,
          ox: rx,
          oy: ry,
          vx: (Math.random() - 0.5) * 0.28,
          vy: (Math.random() - 0.5) * 0.24,
          r: 1 + Math.random() * 1.35,
          alpha: 0.22 + Math.random() * 0.45,
          color: COLORS[i % COLORS.length]
        })
      }
    }
  }

  resize()
  ro = new ResizeObserver(resize)
  ro.observe(canvas)

  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  let t = 0

  const tick = () => {
    ctx.clearRect(0, 0, w, h)
    const cx = w * 0.5
    const cy = h * 0.44

    for (const g of grains) {
      if (props.processing) {
        const dx = cx - g.x
        const dy = cy - g.y
        const dist = Math.hypot(dx, dy) || 1
        // Orbit + gently pull inward
        g.x += (dx / dist) * 0.55 - (dy / dist) * 0.45
        g.y += (dy / dist) * 0.55 + (dx / dist) * 0.45
        if (dist < 16) {
          const angle = Math.random() * Math.PI * 2
          g.x = cx + Math.cos(angle) * Math.max(w, h) * 0.46
          g.y = cy + Math.sin(angle) * Math.min(w, h) * 0.44
        }
      } else if (props.converge) {
        const tx = cx + (g.ox - cx) * 0.52
        const ty = cy + (g.oy - cy) * 0.52
        g.x += (tx - g.x) * 0.045
        g.y += (ty - g.y) * 0.045
      } else {
        g.x += g.vx + Math.sin(t + g.oy * 0.02) * 0.12
        g.y += g.vy + Math.cos(t + g.ox * 0.02) * 0.1
        if (g.x < 4) g.x = w - 4
        if (g.x > w - 4) g.x = 4
        if (g.y < 4) g.y = h - 4
        if (g.y > h - 4) g.y = 4
      }

      ctx.globalAlpha = props.converge || props.processing ? Math.min(0.85, g.alpha + 0.18) : g.alpha * 0.72
      ctx.fillStyle = g.color
      ctx.beginPath()
      ctx.arc(g.x, g.y, g.r, 0, Math.PI * 2)
      ctx.fill()
    }
    ctx.globalAlpha = 1

    if (!reduced) {
      t += 0.016
      rafId = requestAnimationFrame(tick)
    }
  }

  tick()
})

onBeforeUnmount(() => {
  if (rafId) cancelAnimationFrame(rafId)
  ro?.disconnect()
})
</script>

<template>
  <canvas ref="canvasRef" class="dissolve-aura" aria-hidden="true" />
</template>

<style scoped>
.dissolve-aura {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
}
</style>
