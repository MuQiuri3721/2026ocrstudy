<script setup lang="ts">
import { computed, ref, watch } from 'vue'

const props = defineProps<{
  stability: number
  boostedStability: number
  cardKey: number | string
}>()

const svgRef = ref<SVGSVGElement | null>(null)
const hoverDay = ref<number | null>(null)
const animateKey = ref(0)

watch(
  () => [props.cardKey, props.stability],
  () => {
    animateKey.value += 1
    hoverDay.value = null
  }
)

const VIEW_W = 480
const VIEW_H = 164
const PAD_L = 38
const PAD_R = 20
const PAD_T = 18
const PAD_B = 26
const PLOT_W = VIEW_W - PAD_L - PAD_R
const PLOT_H = VIEW_H - PAD_T - PAD_B

function calcRetention(s: number, day: number): number {
  const safeS = Math.max(0.5, s)
  return Math.pow(1 + day / (9 * safeS), -1)
}

function dayToX(day: number): number {
  return PAD_L + (day / 14) * PLOT_W
}

function retToY(r: number): number {
  return PAD_T + (1 - r) * PLOT_H
}

interface Pt {
  day: number
  x: number
  y: number
  pct: number
}

const basePoints = computed<Pt[]>(() =>
  Array.from({ length: 15 }, (_, day) => {
    const r = calcRetention(props.stability, day)
    return { day, x: dayToX(day), y: retToY(r), pct: Math.round(r * 100) }
  })
)

const boostPoints = computed<Pt[]>(() =>
  Array.from({ length: 15 }, (_, day) => {
    const r = calcRetention(props.boostedStability, day)
    return { day, x: dayToX(day), y: retToY(r), pct: Math.round(r * 100) }
  })
)

/** Catmull-Rom 转平滑三次贝塞尔路径 */
function toSmoothPath(pts: Pt[]): string {
  if (pts.length < 2) return ''
  let d = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`
  for (let i = 0; i < pts.length - 1; i += 1) {
    const p0 = pts[Math.max(0, i - 1)]
    const p1 = pts[i]
    const p2 = pts[i + 1]
    const p3 = pts[Math.min(pts.length - 1, i + 2)]
    const cp1x = p1.x + (p2.x - p0.x) / 6
    const cp1y = p1.y + (p2.y - p0.y) / 6
    const cp2x = p2.x - (p3.x - p1.x) / 6
    const cp2y = p2.y - (p3.y - p1.y) / 6
    d += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`
  }
  return d
}

const basePath = computed(() => toSmoothPath(basePoints.value))
const boostPath = computed(() => toSmoothPath(boostPoints.value))

/** 巩固后曲线下方柔光填充 */
const boostAreaPath = computed(() => {
  const first = boostPoints.value[0]
  const last = boostPoints.value[boostPoints.value.length - 1]
  const bottomY = PAD_T + PLOT_H
  return `${boostPath.value} L ${last.x.toFixed(1)} ${bottomY} L ${first.x.toFixed(1)} ${bottomY} Z`
})

/** 两条曲线之间的「记忆增益光谱带」 */
const gainBandPath = computed(() => {
  const revBase = [...basePoints.value].reverse()
  const tail = revBase.map((p) => `L ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ')
  return `${boostPath.value} ${tail} Z`
})

const activeDay = computed(() => (hoverDay.value !== null ? hoverDay.value : 14))
const activeBase = computed(() => basePoints.value[activeDay.value])
const activeBoost = computed(() => boostPoints.value[activeDay.value])
const activeGain = computed(() => Math.max(0, activeBoost.value.pct - activeBase.value.pct))

const tooltipStyle = computed(() => {
  const xPct = (activeBoost.value.x / VIEW_W) * 100
  const alignRight = xPct > 64
  return alignRight
    ? { right: `${(100 - xPct + 2.5).toFixed(1)}%`, left: 'auto' }
    : { left: `${(xPct + 2.5).toFixed(1)}%`, right: 'auto' }
})

function onPointerMove(e: PointerEvent) {
  const el = svgRef.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  if (rect.width <= 0) return
  const relX = ((e.clientX - rect.left) / rect.width) * VIEW_W
  const ratio = Math.max(0, Math.min(1, (relX - PAD_L) / PLOT_W))
  hoverDay.value = Math.round(ratio * 14)
}

function onPointerLeave() {
  hoverDay.value = null
}
</script>

<template>
  <div class="fsrs-chart-shell" @pointermove="onPointerMove" @pointerleave="onPointerLeave">
    <!-- 顶部实时游标状态条（悬停任意一天实时联动） -->
    <div class="chart-telemetry num-tabular">
      <span class="ct-day">
        <i class="ct-pulse" />
        {{ activeDay === 0 ? '今日即时' : `第 ${activeDay} 天预测` }}
      </span>
      <div class="ct-vals">
        <span class="ct-chip ct-chip--blue">巩固后 <strong>{{ activeBoost.pct }}%</strong></span>
        <span class="ct-chip ct-chip--coral">不复习 <strong>{{ activeBase.pct }}%</strong></span>
        <span v-if="activeGain > 0" class="ct-chip ct-chip--teal">+{{ activeGain }}%</span>
      </div>
    </div>

    <!-- 交互式 SVG 曲线画布 -->
    <div class="chart-stage">
      <svg
        ref="svgRef"
        class="chart-svg"
        :viewBox="`0 0 ${VIEW_W} ${VIEW_H}`"
        preserveAspectRatio="none"
        role="img"
        aria-label="FSRS 14日记忆保留预测交互曲线"
      >
        <defs>
          <linearGradient id="fsrsBoostStroke" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stop-color="#38BDF8" />
            <stop offset="55%" stop-color="#4BA3E3" />
            <stop offset="100%" stop-color="#4FD1C5" />
          </linearGradient>
          <linearGradient id="fsrsGainBand" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.30" />
            <stop offset="100%" stop-color="#4FD1C5" stop-opacity="0.06" />
          </linearGradient>
          <linearGradient id="fsrsBaseArea" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.10" />
            <stop offset="100%" stop-color="#0B1320" stop-opacity="0.0" />
          </linearGradient>
          <filter id="fsrsGlow" x="-20%" y="-40%" width="140%" height="180%">
            <feGaussianBlur stdDeviation="2.5" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        <!-- 水平网格线 & Y 轴刻度 -->
        <g class="grid-lines">
          <line :x1="PAD_L" :y1="retToY(1)" :x2="VIEW_W - PAD_R" :y2="retToY(1)" stroke="rgba(125,168,212,0.14)" stroke-dasharray="3 4" />
          <line :x1="PAD_L" :y1="retToY(0.75)" :x2="VIEW_W - PAD_R" :y2="retToY(0.75)" stroke="rgba(79,209,197,0.22)" stroke-dasharray="4 4" />
          <line :x1="PAD_L" :y1="retToY(0.5)" :x2="VIEW_W - PAD_R" :y2="retToY(0.5)" stroke="rgba(125,168,212,0.14)" stroke-dasharray="3 4" />
          <line :x1="PAD_L" :y1="retToY(0)" :x2="VIEW_W - PAD_R" :y2="retToY(0)" stroke="rgba(125,168,212,0.28)" />
        </g>

        <g class="axis-labels">
          <text x="6" :y="retToY(1) + 3.5" fill="#6D8EAE" font-size="10">100%</text>
          <text x="11" :y="retToY(0.75) + 3.5" fill="#4FD1C5" font-size="9.5" opacity="0.85">75%</text>
          <text x="11" :y="retToY(0.5) + 3.5" fill="#6D8EAE" font-size="10">50%</text>
          <text x="17" :y="retToY(0) + 3.5" fill="#6D8EAE" font-size="10">0%</text>
          <text :x="dayToX(0)" :y="VIEW_H - 7" fill="#7D9BB8" font-size="10" text-anchor="start">今日</text>
          <text :x="dayToX(4)" :y="VIEW_H - 7" fill="#6483A2" font-size="9.5" text-anchor="middle">4天后</text>
          <text :x="dayToX(7)" :y="VIEW_H - 7" fill="#7D9BB8" font-size="10" text-anchor="middle">7天后</text>
          <text :x="dayToX(11)" :y="VIEW_H - 7" fill="#6483A2" font-size="9.5" text-anchor="middle">11天后</text>
          <text :x="dayToX(14)" :y="VIEW_H - 7" fill="#7D9BB8" font-size="10" text-anchor="end">14天后</text>
        </g>

        <!-- 底层渐变 + 增益光谱带 -->
        <path :d="boostAreaPath" fill="url(#fsrsBaseArea)" />
        <path :d="gainBandPath" fill="url(#fsrsGainBand)" />

        <!-- 两条平滑曲线（切题时触发描边绘制动效） -->
        <path
          :key="`base-${animateKey}`"
          class="curve-base"
          :d="basePath"
          fill="none"
          stroke="#E06C75"
          stroke-width="1.8"
          stroke-dasharray="5 4"
          stroke-linecap="round"
        />
        <path
          :key="`boost-${animateKey}`"
          class="curve-boost"
          :d="boostPath"
          fill="none"
          stroke="url(#fsrsBoostStroke)"
          stroke-width="2.8"
          stroke-linecap="round"
          filter="url(#fsrsGlow)"
        />

        <!-- 交互垂直准星线 -->
        <line
          :x1="activeBoost.x"
          :y1="PAD_T"
          :x2="activeBoost.x"
          :y2="PAD_T + PLOT_H"
          stroke="rgba(125, 211, 252, 0.42)"
          stroke-width="1"
          stroke-dasharray="3 3"
        />

        <!-- 吸附节点（带呼吸外环） -->
        <circle class="node-halo" :cx="activeBoost.x" :cy="activeBoost.y" r="7" fill="rgba(79, 209, 197, 0.22)" />
        <circle :cx="activeBoost.x" :cy="activeBoost.y" r="4" fill="#4FD1C5" stroke="#0B1320" stroke-width="1.6" />
        <circle :cx="activeBase.x" :cy="activeBase.y" r="3.4" fill="#E06C75" stroke="#0B1320" stroke-width="1.4" />
      </svg>

      <!-- 鼠标悬停时显示的玻璃浮标 -->
      <div v-if="hoverDay !== null" class="scrub-tooltip num-tabular" :style="tooltipStyle">
        <div class="tt-head">第 {{ activeDay }} 天记忆留存</div>
        <div class="tt-row">
          <span class="dot dot--teal" />巩固后 <strong>{{ activeBoost.pct }}%</strong>
        </div>
        <div class="tt-row">
          <span class="dot dot--coral" />不复习 <strong>{{ activeBase.pct }}%</strong>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.fsrs-chart-shell {
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex: 1;
  min-height: 0;
  user-select: none;
}

.chart-telemetry {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.ct-day {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: #a9c7e4;
}

.ct-pulse {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #4fd1c5;
  box-shadow: 0 0 8px rgba(79, 209, 197, 0.8);
}

.ct-vals {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.ct-chip {
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 99px;
  background: rgba(15, 25, 39, 0.85);
  border: 1px solid rgba(75, 114, 152, 0.3);
  color: #9cb6d1;
}

.ct-chip strong {
  font-weight: 700;
  margin-left: 2px;
}

.ct-chip--blue strong { color: #67c5ff; }
.ct-chip--coral strong { color: #f08a93; }
.ct-chip--teal {
  color: #5eead4;
  font-weight: 700;
  background: rgba(20, 184, 166, 0.12);
  border-color: rgba(79, 209, 197, 0.35);
}

.chart-stage {
  position: relative;
  flex: 1;
  min-height: 146px;
  border-radius: 11px;
  background:
    radial-gradient(ellipse 85% 70% at 75% 15%, rgba(56, 189, 248, 0.08), transparent 65%),
    linear-gradient(180deg, rgba(11, 20, 33, 0.92), rgba(9, 16, 27, 0.96));
  border: 1px solid rgba(72, 114, 156, 0.32);
  overflow: hidden;
  cursor: crosshair;
}

.chart-svg {
  width: 100%;
  height: 100%;
  min-height: 146px;
  display: block;
}

.curve-boost {
  stroke-dasharray: 640;
  stroke-dashoffset: 640;
  animation: drawBoost 0.72s cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

@keyframes drawBoost {
  to {
    stroke-dashoffset: 0;
  }
}

.node-halo {
  transform-box: fill-box;
  transform-origin: center;
  animation: nodePulse 2.4s ease-in-out infinite;
}

@keyframes nodePulse {
  0%, 100% {
    transform: scale(1);
    opacity: 0.75;
  }
  50% {
    transform: scale(1.45);
    opacity: 0.2;
  }
}

.scrub-tooltip {
  position: absolute;
  top: 10px;
  padding: 7px 10px;
  border-radius: 8px;
  background: rgba(12, 22, 36, 0.92);
  border: 1px solid rgba(94, 234, 212, 0.35);
  box-shadow: 0 8px 22px rgba(2, 8, 18, 0.55);
  pointer-events: none;
  z-index: 4;
  min-width: 118px;
}

.tt-head {
  font-size: 10.5px;
  font-weight: 700;
  color: #cfe4f8;
  margin-bottom: 4px;
}

.tt-row {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: #96b2ce;
  line-height: 1.5;
}

.tt-row strong {
  margin-left: auto;
  color: #eef6ff;
}

.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

.dot--teal { background: #4fd1c5; }
.dot--coral { background: #e06c75; }
</style>
