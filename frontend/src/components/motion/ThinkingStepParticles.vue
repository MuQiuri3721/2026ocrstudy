<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RotateCcw } from 'lucide-vue-next'
import { useCanvasVisibility } from '@/composables/useCanvasVisibility'

const props = withDefaults(
  defineProps<{
    working: boolean
    steps?: string[]
  }>(),
  {
    steps: () => ['检索课标原文', '匹配先修链', '校验引用闭合', '组织苏格拉底引导', '生成完毕']
  }
)

const canvasRef = ref<HTMLCanvasElement | null>(null)
const activeStage = ref(0)
let rafId = 0
let lastDraw = 0
let stageTimer: number | null = null
const { isVisible } = useCanvasVisibility(canvasRef, () => {
  if (!rafId) rafId = window.requestAnimationFrame(draw)
})

interface Particle {
  x: number
  y: number
  tx: number
  ty: number
  color: string
  r: number
}

const COUNT = 56
const W = 72
const H = 44
const particles: Particle[] = Array.from({ length: COUNT }, (_, i) => ({
  x: W / 2,
  y: H / 2,
  tx: W / 2,
  ty: H / 2,
  color: i % 3 === 0 ? '#5eead4' : '#66beff',
  r: i % 4 === 0 ? 1.8 : 1.3
}))

function computeTargets(stage: number) {
  const cx = W / 2
  const cy = H / 2
  particles.forEach((p, i) => {
    const t = (i / COUNT) * Math.PI * 2
    if (stage === 0) {
      // Radar circle
      const rad = 14 + (i % 3) * 3
      p.tx = cx + Math.cos(t) * rad
      p.ty = cy + Math.sin(t) * rad * 0.78
    } else if (stage === 1) {
      // Prerequisite graph clusters (3 nodes)
      const cluster = i % 3
      const ox = cluster === 0 ? cx - 18 : cluster === 1 ? cx : cx + 18
      const oy = cluster === 1 ? cy - 7 : cy + 6
      const a = (i / (COUNT / 3)) * Math.PI * 2
      p.tx = ox + Math.cos(a) * 6.5
      p.ty = oy + Math.sin(a) * 6.5
    } else if (stage === 2) {
      // Citation shield diamond
      const side = i % 4
      const u = ((i / 4) % (COUNT / 4)) / (COUNT / 4)
      const pts = [
        [cx, cy - 16],
        [cx + 18, cy],
        [cx, cy + 16],
        [cx - 18, cy]
      ]
      const a = pts[side]
      const b = pts[(side + 1) % 4]
      p.tx = a[0] + (b[0] - a[0]) * u
      p.ty = a[1] + (b[1] - a[1]) * u
    } else if (stage === 3) {
      // Wave guidance
      const u = i / (COUNT - 1)
      p.tx = 8 + u * (W - 16)
      p.ty = cy + Math.sin(u * Math.PI * 3) * 10
    } else {
      // Checkmark
      const u = i / (COUNT - 1)
      if (u < 0.38) {
        const k = u / 0.38
        p.tx = 18 + k * 12
        p.ty = cy + k * 10
      } else {
        const k = (u - 0.38) / 0.62
        p.tx = 30 + k * 24
        p.ty = cy + 10 - k * 22
      }
    }
  })
}

function draw(now = 0) {
  rafId = 0
  if (!isVisible.value) return
  if (now && now - lastDraw < 33) {
    rafId = window.requestAnimationFrame(draw)
    return
  }
  lastDraw = now
  const canvas = canvasRef.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.clearRect(0, 0, W, H)

  const tNow = now * 0.003
  for (let i = 0; i < particles.length; i++) {
    const p = particles[i]
    p.x += (p.tx - p.x) * 0.18
    p.y += (p.ty - p.y) * 0.18
    const jitterX = Math.sin(tNow + i) * 0.45
    const jitterY = Math.cos(tNow * 1.1 + i) * 0.45
    ctx.beginPath()
    ctx.fillStyle = p.color
    ctx.globalAlpha = 0.88
    ctx.arc(p.x + jitterX, p.y + jitterY, p.r, 0, Math.PI * 2)
    ctx.fill()
  }
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  if (!reducedMotion && isVisible.value) {
    rafId = window.requestAnimationFrame(draw)
  }
}

function startCycle() {
  if (stageTimer) window.clearInterval(stageTimer)
  activeStage.value = 0
  computeTargets(0)
  stageTimer = window.setInterval(() => {
    const maxStage = props.working ? Math.min(3, props.steps.length - 1) : props.steps.length - 1
    if (activeStage.value < maxStage) {
      activeStage.value += 1
      computeTargets(activeStage.value)
    } else if (props.working) {
      activeStage.value = 0
      computeTargets(0)
    } else if (stageTimer) {
      window.clearInterval(stageTimer)
      stageTimer = null
    }
  }, 880)
}

function replay() {
  startCycle()
}

watch(
  () => props.working,
  (val) => {
    if (val) {
      startCycle()
    } else {
      if (stageTimer) window.clearInterval(stageTimer)
      activeStage.value = props.steps.length - 1
      computeTargets(activeStage.value)
    }
  },
  { immediate: true }
)

onMounted(() => {
  const canvas = canvasRef.value
  if (canvas) {
    const dpr = Math.min(window.devicePixelRatio || 1, 1.5)
    canvas.width = W * dpr
    canvas.height = H * dpr
    const ctx = canvas.getContext('2d')
    ctx?.scale(dpr, dpr)
  }
  computeTargets(activeStage.value)
  rafId = window.requestAnimationFrame(draw)
})

onBeforeUnmount(() => {
  window.cancelAnimationFrame(rafId)
  if (stageTimer) window.clearInterval(stageTimer)
})
</script>

<template>
  <div class="tp-wrap">
    <canvas ref="canvasRef" class="tp-canvas" aria-hidden="true" :style="{ width: `${W}px`, height: `${H}px` }" />
    <div class="tp-body">
      <div class="tp-head">
        <span class="tp-label">{{ steps[activeStage] || '推理中' }}</span>
        <button type="button" class="tp-replay" title="重放粒子推演" @click="replay">
          <RotateCcw :size="11" />重放
        </button>
      </div>
      <div class="tp-steps">
        <button
          v-for="(s, idx) in steps"
          :key="s"
          type="button"
          class="tp-pill"
          :class="{ 'is-active': idx === activeStage, 'is-done': idx < activeStage }"
          @click="activeStage = idx; computeTargets(idx)"
        >
          {{ idx + 1 }}. {{ s }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tp-wrap {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  border-radius: 12px;
  background: rgba(16, 26, 40, 0.86);
  border: 1px solid rgba(75, 163, 227, 0.34);
  backdrop-filter: blur(8px);
}

.tp-canvas {
  flex-shrink: 0;
  border-radius: 8px;
  background: rgba(11, 19, 30, 0.72);
  border: 1px solid rgba(75, 163, 227, 0.22);
}

.tp-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.tp-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.tp-label {
  font-size: 12.5px;
  font-weight: 600;
  color: #dff2ff;
}

.tp-replay {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  border-radius: 6px;
  border: 1px solid rgba(82, 118, 154, 0.42);
  background: rgba(24, 38, 56, 0.8);
  color: #8fb4d6;
  font-size: 11px;
  cursor: pointer;
}

.tp-replay:hover {
  color: #e6f3ff;
  border-color: rgba(75, 163, 227, 0.6);
}

.tp-steps {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.tp-pill {
  padding: 2px 8px;
  border-radius: 99px;
  border: 1px solid rgba(68, 98, 130, 0.35);
  background: rgba(20, 32, 48, 0.65);
  color: #7c9bb8;
  font-size: 11px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.tp-pill.is-done {
  color: #79d8c9;
  border-color: rgba(61, 165, 153, 0.35);
}

.tp-pill.is-active {
  color: #edf7ff;
  background: rgba(75, 163, 227, 0.24);
  border-color: rgba(75, 163, 227, 0.65);
}
</style>
