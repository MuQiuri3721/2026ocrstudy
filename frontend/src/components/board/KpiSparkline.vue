<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    data: number[]
    color?: string
    width?: number
    height?: number
  }>(),
  {
    color: '#38BDF8',
    width: 112,
    height: 28
  }
)

const uid = `sp-${Math.random().toString(36).slice(2, 8)}`

const points = computed(() => {
  const arr = props.data.length >= 2 ? props.data : [0.5, 0.5]
  const min = Math.min(...arr)
  const max = Math.max(...arr)
  const span = max - min || 1
  const padX = 3
  const padY = 4
  const innerW = props.width - padX * 2
  const innerH = props.height - padY * 2

  return arr.map((v, i) => ({
    x: padX + (i / (arr.length - 1)) * innerW,
    y: padY + (1 - (v - min) / span) * innerH
  }))
})

const linePath = computed(() => {
  const pts = points.value
  if (!pts.length) return ''
  return pts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ')
})

const areaPath = computed(() => {
  const pts = points.value
  if (!pts.length) return ''
  const first = pts[0]
  const last = pts[pts.length - 1]
  return `${linePath.value} L ${last.x.toFixed(1)} ${props.height} L ${first.x.toFixed(1)} ${props.height} Z`
})

const lastPt = computed(() => points.value[points.value.length - 1] || { x: 0, y: 0 })
</script>

<template>
  <svg
    class="kpi-sparkline"
    :width="width"
    :height="height"
    :viewBox="`0 0 ${width} ${height}`"
    aria-hidden="true"
  >
    <defs>
      <linearGradient :id="uid" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" :stop-color="color" stop-opacity="0.32" />
        <stop offset="100%" :stop-color="color" stop-opacity="0" />
      </linearGradient>
    </defs>
    <path :d="areaPath" :fill="`url(#${uid})`" />
    <path
      :d="linePath"
      fill="none"
      :stroke="color"
      stroke-width="1.6"
      stroke-linecap="round"
      stroke-linejoin="round"
      class="spark-stroke"
    />
    <circle :cx="lastPt.x" :cy="lastPt.y" r="2.4" :fill="color" class="spark-dot" />
  </svg>
</template>

<style scoped>
.kpi-sparkline {
  display: block;
  overflow: visible;
  flex-shrink: 0;
}

.spark-stroke {
  stroke-dasharray: 240;
  stroke-dashoffset: 0;
  animation: sparkDraw 0.9s cubic-bezier(0.16, 1, 0.3, 1) both;
}

.spark-dot {
  filter: drop-shadow(0 0 4px currentColor);
  will-change: opacity;
  animation: dotBreathe 2.8s ease-in-out infinite;
}

@keyframes sparkDraw {
  from {
    stroke-dashoffset: 240;
  }
  to {
    stroke-dashoffset: 0;
  }
}

@keyframes dotBreathe {
  0%,
  100% {
    opacity: 0.78;
  }
  50% {
    opacity: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .spark-stroke,
  .spark-dot {
    animation: none !important;
  }
}
</style>
