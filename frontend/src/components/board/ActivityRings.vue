<script setup lang="ts">
import { computed, ref } from 'vue'

export interface ActivityRingItem {
  label: string
  value: number // 0..100
  color: string
  sub?: string
}

const props = withDefaults(
  defineProps<{
    rings: ActivityRingItem[]
    size?: number
  }>(),
  {
    size: 164
  }
)

const hoveredIdx = ref<number | null>(null)

const activeRing = computed(() => {
  if (hoveredIdx.value !== null && props.rings[hoveredIdx.value]) {
    return props.rings[hoveredIdx.value]
  }
  return props.rings[0] ?? { label: '综合进度', value: 0, color: '#38BDF8' }
})

const ringMetrics = computed(() => {
  const cx = props.size / 2
  const stroke = props.size < 148 ? 7.5 : 9
  const gap = props.size < 148 ? 3.5 : 4.5
  return props.rings.slice(0, 3).map((item, idx) => {
    const r = cx - stroke / 2 - 3 - idx * (stroke + gap)
    const c = 2 * Math.PI * r
    const clamped = Math.max(0, Math.min(100, item.value))
    const offset = c * (1 - clamped / 100)
    return { ...item, r, c, offset, stroke, idx }
  })
})
</script>

<template>
  <div class="activity-rings">
    <div class="rings-svg-wrap" :style="{ width: `${size}px`, height: `${size}px` }">
      <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`">
        <g v-for="m in ringMetrics" :key="m.label">
          <circle
            :cx="size / 2"
            :cy="size / 2"
            :r="m.r"
            fill="none"
            stroke="#131D2A"
            :stroke-width="m.stroke"
          />
          <circle
            class="ring-arc"
            :class="{ dimmed: hoveredIdx !== null && hoveredIdx !== m.idx }"
            :cx="size / 2"
            :cy="size / 2"
            :r="m.r"
            fill="none"
            :stroke="m.color"
            :stroke-width="m.stroke"
            stroke-linecap="round"
            :stroke-dasharray="m.c"
            :stroke-dashoffset="m.offset"
            :transform="`rotate(-90 ${size / 2} ${size / 2})`"
            @mouseenter="hoveredIdx = m.idx"
            @mouseleave="hoveredIdx = null"
          />
        </g>
      </svg>
      <div class="rings-center num-tabular">
        <div class="rings-center__val" :style="{ color: activeRing.color }">
          {{ Math.round(activeRing.value) }}<span>%</span>
        </div>
        <div class="rings-center__lbl">{{ activeRing.label }}</div>
      </div>
    </div>

    <div class="rings-legend">
      <div
        v-for="(item, idx) in rings.slice(0, 3)"
        :key="item.label"
        class="legend-row"
        :class="{ active: hoveredIdx === idx }"
        @mouseenter="hoveredIdx = idx"
        @mouseleave="hoveredIdx = null"
      >
        <span class="legend-dot" :style="{ background: item.color, boxShadow: `0 0 8px ${item.color}` }" />
        <div class="legend-info">
          <div class="legend-name">{{ item.label }}</div>
          <div v-if="item.sub" class="legend-sub">{{ item.sub }}</div>
        </div>
        <strong class="legend-val num-tabular" :style="{ color: item.color }">{{ Math.round(item.value) }}%</strong>
      </div>
    </div>
  </div>
</template>

<style scoped>
.activity-rings {
  display: flex;
  align-items: center;
  gap: 20px;
}

.rings-svg-wrap {
  position: relative;
  flex-shrink: 0;
}

.ring-arc {
  cursor: pointer;
  transition: stroke-dashoffset 0.85s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.2s ease, filter 0.2s ease;
  filter: drop-shadow(0 0 5px rgba(56, 189, 248, 0.28));
}

.ring-arc.dimmed {
  opacity: 0.28;
}

.rings-center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  pointer-events: none;
  text-align: center;
}

.rings-center__val {
  font-size: 17px;
  font-weight: 700;
  line-height: 1.05;
}

.rings-center__val span {
  font-size: 10.5px;
  font-weight: 500;
  margin-left: 1px;
}

.rings-center__lbl {
  margin-top: 2px;
  font-size: 10px;
  color: var(--ink-muted);
  max-width: 62px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rings-legend {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.legend-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 7px 10px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: rgba(16, 26, 38, 0.65);
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease;
}

.legend-row.active,
.legend-row:hover {
  border-color: rgba(56, 189, 248, 0.45);
  background: rgba(47, 148, 234, 0.12);
}

.legend-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.legend-info {
  flex: 1;
  min-width: 0;
}

.legend-name {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
}

.legend-sub {
  font-size: 10.5px;
  color: var(--ink-muted);
  margin-top: 1px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.legend-val {
  font-size: 14px;
  font-weight: 700;
}

@media (max-width: 640px) {
  .activity-rings {
    flex-direction: column;
    align-items: stretch;
  }
  .rings-svg-wrap {
    margin: 0 auto;
  }
}
</style>
