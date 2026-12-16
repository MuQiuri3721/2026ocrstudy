<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { reduceMotion } from '@/composables/useMotion'

interface SparkBurst {
  x: number
  y: number
  start: number
  color: string
  duration: number
}

const canvasRef = ref<HTMLCanvasElement | null>(null)
const bursts: SparkBurst[] = []
let rafId = 0
let dpr = 1
let width = 0
let height = 0

function syncSize() {
  const canvas = canvasRef.value
  if (!canvas) return
  dpr = Math.min(2, window.devicePixelRatio || 1)
  width = window.innerWidth
  height = window.innerHeight
  canvas.width = Math.round(width * dpr)
  canvas.height = Math.round(height * dpr)
}

// 单次爆点的最大绘制半径（CSS 像素）：外环 24 + 线宽/十字余量
const BURST_EXTENT = 30

function drawFrame(now: number) {
  const canvas = canvasRef.value
  const ctx = canvas?.getContext('2d')
  if (!canvas || !ctx) {
    rafId = 0
    return
  }

  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

  // 先剔除过期爆点，再只清各自的局部小方块。
  // 原先每帧 clearRect 整屏（1440×900），点一下等于连续擦 20 多帧全屏，
  // 固定覆盖层的全屏重绘正是点击发涩的主因。
  for (let i = bursts.length - 1; i >= 0; i -= 1) {
    if (now - bursts[i].start >= bursts[i].duration) bursts.splice(i, 1)
  }

  for (let i = 0; i < bursts.length; i += 1) {
    const b = bursts[i]
    ctx.clearRect(b.x - BURST_EXTENT, b.y - BURST_EXTENT, BURST_EXTENT * 2, BURST_EXTENT * 2)
  }

  for (let i = bursts.length - 1; i >= 0; i -= 1) {
    const b = bursts[i]
    const elapsed = now - b.start
    const p = elapsed / b.duration
    if (p >= 1) continue

    const ease = 1 - Math.pow(1 - p, 3)
    const alpha = Math.max(0, 1 - p * p)

    ctx.save()
    ctx.strokeStyle = b.color
    ctx.globalAlpha = alpha

    // 1. Expanding delicate reticle ring
    const ringRadius = 4 + ease * 20
    ctx.lineWidth = 1.1
    ctx.beginPath()
    ctx.arc(b.x, b.y, ringRadius, 0, Math.PI * 2)
    ctx.stroke()

    // 2. Crisp 8-ray optical ticks
    const rStart = 7 + ease * 11
    const rEnd = rStart + (1 - p) * 9 + 2
    ctx.lineWidth = 1.4
    for (let k = 0; k < 8; k += 1) {
      const a = (k / 8) * Math.PI * 2
      const cos = Math.cos(a)
      const sin = Math.sin(a)
      ctx.beginPath()
      ctx.moveTo(b.x + cos * rStart, b.y + sin * rStart)
      ctx.lineTo(b.x + cos * rEnd, b.y + sin * rEnd)
      ctx.stroke()
    }

    // 3. Tiny center crosshair
    if (p < 0.65) {
      ctx.globalAlpha = alpha * 0.85
      ctx.lineWidth = 1
      ctx.beginPath()
      ctx.moveTo(b.x - 4, b.y)
      ctx.lineTo(b.x + 4, b.y)
      ctx.moveTo(b.x, b.y - 4)
      ctx.lineTo(b.x, b.y + 4)
      ctx.stroke()
    }

    ctx.restore()
  }

  if (bursts.length > 0) {
    rafId = window.requestAnimationFrame(drawFrame)
  } else {
    rafId = 0
  }
}

function onPointerDown(e: PointerEvent) {
  if (e.button !== 0 && e.pointerType === 'mouse') return
  if (reduceMotion()) return
  const target = e.target as HTMLElement | null
  const isVermilion = Boolean(target?.closest('[data-spark="vermilion"]'))
  bursts.push({
    x: e.clientX,
    y: e.clientY,
    start: performance.now(),
    color: isVermilion ? '#F43F5E' : '#38BDF8',
    duration: 360
  })
  if (!rafId) {
    rafId = window.requestAnimationFrame(drawFrame)
  }
}

onMounted(() => {
  syncSize()
  window.addEventListener('resize', syncSize, { passive: true })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', syncSize)
  if (rafId) {
    window.cancelAnimationFrame(rafId)
    rafId = 0
  }
  bursts.length = 0
})
</script>

<template>
  <div class="spark-host" @pointerdown.capture="onPointerDown">
    <slot />
    <canvas ref="canvasRef" class="spark-canvas" aria-hidden="true" />
  </div>
</template>

<style scoped>
.spark-host {
  position: relative;
}

.spark-canvas {
  position: fixed;
  inset: 0;
  width: 100vw;
  height: 100vh;
  pointer-events: none;
  z-index: 90;
}
</style>
