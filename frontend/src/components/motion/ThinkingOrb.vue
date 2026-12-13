<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

const props = withDefaults(
  defineProps<{
    size?: number
    speed?: number
    interactive?: boolean
  }>(),
  {
    size: 72,
    speed: 1,
    interactive: true
  }
)

const canvasRef = ref<HTMLCanvasElement | null>(null)
let rafId = 0
let pointerX = -999
let pointerY = -999

interface Particle {
  ring: number
  angle: number
  radiusOffset: number
  color: string
  size: number
  tiltX: number
  tiltZ: number
  speedMul: number
}

const PALETTE = ['#38BDF8', '#64D2FF', '#2DD4BF', '#818CF8', '#2F94EA']

function createParticles(): Particle[] {
  const list: Particle[] = []
  const ringTilts = [
    { tiltX: 1.08, tiltZ: 0.25, speedMul: 1.0 },
    { tiltX: 1.05, tiltZ: 1.32, speedMul: -0.82 },
    { tiltX: 1.12, tiltZ: 2.38, speedMul: 0.68 }
  ]
  for (let i = 0; i < 180; i++) {
    const ring = i % 3
    const cfg = ringTilts[ring]
    list.push({
      ring,
      angle: ((i / 60) * Math.PI * 2) + ring * 0.4,
      radiusOffset: ((i * 17) % 11 - 5) * 0.015,
      color: PALETTE[i % PALETTE.length],
      size: i % 5 === 0 ? 1.85 : 1.25,
      tiltX: cfg.tiltX,
      tiltZ: cfg.tiltZ,
      speedMul: cfg.speedMul
    })
  }
  return list
}

function onPointerMove(e: PointerEvent) {
  if (!props.interactive || !canvasRef.value) return
  const rect = canvasRef.value.getBoundingClientRect()
  pointerX = e.clientX - rect.left
  pointerY = e.clientY - rect.top
}

function onPointerLeave() {
  pointerX = -999
  pointerY = -999
}

onMounted(() => {
  const canvas = canvasRef.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  const dpr = Math.min(window.devicePixelRatio || 1, 2)
  const w = props.size
  const h = props.size
  canvas.width = Math.round(w * dpr)
  canvas.height = Math.round(h * dpr)
  ctx.scale(dpr, dpr)

  const particles = createParticles()
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  let t = 0

  const renderFrame = () => {
    ctx.clearRect(0, 0, w, h)
    const cx = w / 2
    const cy = h / 2
    const baseR = w * 0.36

    // Subtle core glow
    const grad = ctx.createRadialGradient(cx, cy, 1, cx, cy, baseR * 0.95)
    grad.addColorStop(0, 'rgba(56, 189, 248, 0.24)')
    grad.addColorStop(0.55, 'rgba(47, 148, 234, 0.07)')
    grad.addColorStop(1, 'rgba(20, 30, 43, 0)')
    ctx.fillStyle = grad
    ctx.beginPath()
    ctx.arc(cx, cy, baseR * 0.95, 0, Math.PI * 2)
    ctx.fill()

    const breath = 1 + Math.sin(t * 1.4) * 0.045

    for (const p of particles) {
      const a = p.angle + t * p.speedMul * props.speed
      const r = baseR * (1 + p.radiusOffset) * breath
      const x0 = Math.cos(a) * r
      const y0 = Math.sin(a) * r

      // Rotate around X (tilt)
      const y1 = y0 * Math.cos(p.tiltX)
      const z1 = y0 * Math.sin(p.tiltX)

      // Rotate around Z (orbit inclination + slow precession)
      const rz = p.tiltZ + t * 0.22 * props.speed
      let sx = cx + (x0 * Math.cos(rz) - y1 * Math.sin(rz))
      let sy = cy + (x0 * Math.sin(rz) + y1 * Math.cos(rz))

      // Pointer repulsion
      if (props.interactive && pointerX > -500) {
        const dx = sx - pointerX
        const dy = sy - pointerY
        const dist = Math.hypot(dx, dy)
        const influence = w * 0.38
        if (dist > 0.5 && dist < influence) {
          const push = ((influence - dist) / influence) * (w * 0.14)
          sx += (dx / dist) * push
          sy += (dy / dist) * push
        }
      }

      const depth = (z1 / baseR + 1) * 0.5
      const alpha = 0.28 + depth * 0.72
      const dotR = p.size * (0.65 + depth * 0.55) * (w / 72)

      ctx.globalAlpha = alpha
      ctx.fillStyle = p.color
      ctx.beginPath()
      ctx.arc(sx, sy, Math.max(0.75, dotR), 0, Math.PI * 2)
      ctx.fill()
    }
    ctx.globalAlpha = 1

    if (!reducedMotion) {
      t += 0.018
      rafId = requestAnimationFrame(renderFrame)
    }
  }

  renderFrame()
})

onBeforeUnmount(() => {
  if (rafId) cancelAnimationFrame(rafId)
})
</script>

<template>
  <canvas
    ref="canvasRef"
    class="thinking-orb"
    :style="{ width: `${size}px`, height: `${size}px` }"
    aria-hidden="true"
    @pointermove="onPointerMove"
    @pointerleave="onPointerLeave"
  />
</template>

<style scoped>
.thinking-orb {
  display: block;
  flex-shrink: 0;
  cursor: pointer;
}
</style>
