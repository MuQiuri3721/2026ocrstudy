<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '@/api/client'
import type { StudyHeatmapCell, StudyHeatmapResponse } from '@/types/domain'

const loading = ref(true)
const data = ref<StudyHeatmapResponse | null>(null)
const error = ref('')
const hoveredCell = ref<StudyHeatmapCell | null>(null)

const LEVEL_LABEL = ['未学习', '少量', '中等', '较多', '高强度']
const WEEKDAYS = ['一', '', '三', '', '五', '', '日']

/** 90 天按周对齐成 7 行 × N 列，周一在上 */
const grid = computed(() => {
  const cells = data.value?.cells ?? []
  if (!cells.length) return [] as Array<Array<StudyHeatmapCell | null>>
  const first = new Date(`${cells[0].date}T00:00:00`)
  const offset = (first.getDay() + 6) % 7 // 周一 = 0
  const padded: Array<StudyHeatmapCell | null> = [
    ...Array.from({ length: offset }, () => null),
    ...cells
  ]
  while (padded.length % 7 !== 0) padded.push(null)
  const weeks: Array<Array<StudyHeatmapCell | null>> = []
  for (let i = 0; i < padded.length; i += 7) weeks.push(padded.slice(i, i + 7))
  return weeks
})

const breakdownItems = computed(() => {
  const cells = data.value?.cells ?? []
  const totals = { reviews: 0, tasks: 0, snapshots: 0, checkins: 0, socratic: 0 }
  for (const c of cells) {
    totals.reviews += c.breakdown?.reviews ?? 0
    totals.tasks += c.breakdown?.tasks ?? 0
    totals.snapshots += c.breakdown?.snapshots ?? 0
    totals.checkins += c.breakdown?.checkins ?? 0
    totals.socratic += c.breakdown?.socratic ?? 0
  }
  const rows = [
    { key: 'reviews', label: 'FSRS 错题复习', count: totals.reviews, color: '#4BA3E3' },
    { key: 'tasks', label: '试卷解析入库', count: totals.tasks, color: '#3DA599' },
    { key: 'socratic', label: '苏格拉底对话', count: totals.socratic, color: '#818CF8' },
    { key: 'checkins', label: '7 日计划打卡', count: totals.checkins, color: '#D4A24C' },
    { key: 'snapshots', label: '掌握度快照', count: totals.snapshots, color: '#7D95B2' }
  ]
  const max = Math.max(1, ...rows.map((r) => r.count))
  return rows.map((r) => ({ ...r, pct: Math.round((r.count / max) * 100) }))
})

const activeRate = computed(() => {
  if (!data.value || !data.value.days) return 0
  return Math.round((data.value.activeDays / data.value.days) * 100)
})

const avgPerActiveDay = computed(() => {
  if (!data.value || !data.value.activeDays) return '0.0'
  return (data.value.totalEvents / data.value.activeDays).toFixed(1)
})

async function load() {
  loading.value = true
  try {
    data.value = await api.getStudyHeatmap(90)
  } catch (e) {
    error.value = e instanceof Error ? e.message : '热力图加载失败'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <section class="paper-card panel-card heatmap-card" v-loading="loading">
    <div class="panel-head">
      <div>
        <h3 class="panel-title">近 90 天学习活跃度</h3>
        <p class="panel-desc">试卷解析、复习评级、掌握度快照、打卡与苏格拉底对话合并计数</p>
      </div>
      <div class="heatmap-stats num-tabular" v-if="data">
        <span>累计 <strong>{{ data.totalEvents }}</strong> 次</span>
        <span>活跃 <strong>{{ data.activeDays }}</strong> 天 ({{ activeRate }}%)</span>
        <span>当前连续 <strong>{{ data.currentStreak }}</strong> 天</span>
        <span>最长连续 <strong>{{ data.longestStreak }}</strong> 天</span>
      </div>
    </div>

    <p v-if="error" class="field-caption">{{ error }}</p>
    <div v-else class="heatmap-body">
      <!-- 左侧：放大后的深蓝热力矩阵 + 星期标尺 + 悬停明细 -->
      <div class="heatmap-left">
        <div class="matrix-frame">
          <div class="weekday-col" aria-hidden="true">
            <span v-for="(d, idx) in WEEKDAYS" :key="idx">{{ d }}</span>
          </div>
          <div class="heatmap-grid">
            <div v-for="(week, wi) in grid" :key="wi" class="heatmap-col">
              <span
                v-for="(cell, ci) in week"
                :key="ci"
                class="heatmap-cell"
                :class="[cell ? `lv-${cell.level}` : 'lv-empty', { active: cell && hoveredCell?.date === cell.date }]"
                :title="cell ? `${cell.date} · ${cell.count} 次（${LEVEL_LABEL[cell.level]}）` : ''"
                @mouseenter="cell && (hoveredCell = cell)"
                @mouseleave="hoveredCell = null"
              />
            </div>
          </div>
        </div>

        <div class="matrix-footer num-tabular">
          <span class="hover-readout">
            <template v-if="hoveredCell">
              <strong>{{ hoveredCell.date }}</strong> · {{ hoveredCell.count }} 次（复习 {{ hoveredCell.breakdown.reviews }} / 试卷 {{ hoveredCell.breakdown.tasks }} / 对话 {{ hoveredCell.breakdown.socratic }}）
            </template>
            <template v-else>
              悬停任意色块查看当日明细 · 活跃日均 {{ avgPerActiveDay }} 次
            </template>
          </span>
          <div class="heatmap-legend">
            <span>少</span>
            <span v-for="lv in [0, 1, 2, 3, 4]" :key="lv" class="legend-cell" :class="`lv-${lv}`" />
            <span>多</span>
          </div>
        </div>
      </div>

      <!-- 右侧：90 天行为构成条形分布，消除右侧留白 -->
      <div class="heatmap-right">
        <div class="breakdown-head">
          <span>学习事件构成分布</span>
          <span class="breakdown-sub num-tabular">共 {{ data?.totalEvents ?? 0 }} 次</span>
        </div>
        <div class="breakdown-list num-tabular">
          <div v-for="item in breakdownItems" :key="item.key" class="bd-row">
            <span class="bd-label">{{ item.label }}</span>
            <div class="bd-track">
              <div class="bd-fill" :style="{ width: `${Math.max(4, item.pct)}%`, background: item.color }" />
            </div>
            <strong class="bd-val">{{ item.count }}</strong>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.heatmap-card .panel-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}

.heatmap-card .panel-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--ink-primary);
  margin: 0;
}

.heatmap-card .panel-desc {
  margin: 3px 0 0;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.heatmap-stats {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.heatmap-stats strong {
  color: var(--ink-primary);
  font-size: 13px;
}

.heatmap-body {
  display: grid;
  grid-template-columns: auto minmax(260px, 1fr);
  gap: 24px;
  align-items: stretch;
}

.heatmap-left {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
  overflow-x: auto;
}

.matrix-frame {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}

.weekday-col {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding-top: 1px;
}

.weekday-col span {
  height: 16px;
  line-height: 16px;
  font-size: 10px;
  color: var(--ink-subtle);
  text-align: right;
  width: 12px;
}

.heatmap-grid {
  display: flex;
  gap: 5px;
}

.heatmap-col {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.heatmap-cell {
  width: 16px;
  height: 16px;
  border-radius: 3px;
  border: 1px solid rgba(124, 212, 253, 0.06);
  transition: transform 0.12s ease, border-color 0.12s ease;
  cursor: pointer;
}

.heatmap-cell:hover,
.heatmap-cell.active {
  transform: scale(1.16);
  border-color: rgba(95, 174, 227, 0.75);
}

.legend-cell {
  width: 12px;
  height: 12px;
  border-radius: 3px;
  border: 1px solid rgba(124, 212, 253, 0.08);
}

.lv-empty {
  background: transparent;
  border-color: transparent;
  pointer-events: none;
}

.lv-0 {
  background: #152130;
}

.lv-1 {
  background: #1d3e5e;
}

.lv-2 {
  background: #286294;
}

.lv-3 {
  background: #388cc4;
}

.lv-4 {
  background: #4ba3e3;
}

.matrix-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 11px;
  color: var(--ink-muted);
}

.hover-readout strong {
  color: #5faee3;
}

.heatmap-legend {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

/* 右侧事件构成明细 */
.heatmap-right {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 10px;
  padding-left: 22px;
  border-left: 1px solid var(--border-hairline);
  min-width: 0;
}

.breakdown-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
}

.breakdown-sub {
  font-size: 11px;
  font-weight: 500;
  color: var(--ink-subtle);
}

.breakdown-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.bd-row {
  display: grid;
  grid-template-columns: 88px minmax(0, 1fr) 32px;
  align-items: center;
  gap: 10px;
}

.bd-label {
  font-size: 11.5px;
  color: var(--ink-secondary);
  white-space: nowrap;
}

.bd-track {
  height: 7px;
  border-radius: 4px;
  background: #131d2a;
  overflow: hidden;
}

.bd-fill {
  height: 100%;
  border-radius: 4px;
  transition: width 0.55s cubic-bezier(0.16, 1, 0.3, 1);
}

.bd-val {
  text-align: right;
  font-size: 12px;
  color: var(--ink-primary);
}

@media (max-width: 960px) {
  .heatmap-body {
    grid-template-columns: 1fr;
    gap: 16px;
  }
  .heatmap-right {
    padding-left: 0;
    padding-top: 14px;
    border-left: none;
    border-top: 1px solid var(--border-hairline);
  }
}
</style>
