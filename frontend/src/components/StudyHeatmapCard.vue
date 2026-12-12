<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '@/api/client'
import type { StudyHeatmapResponse } from '@/types/domain'

const loading = ref(true)
const data = ref<StudyHeatmapResponse | null>(null)
const error = ref('')

const LEVEL_LABEL = ['未学习', '少量', '中等', '较多', '高强度']

/** 90 天按周对齐成 7 行 × N 列，周一在上 */
const grid = computed(() => {
  const cells = data.value?.cells ?? []
  if (!cells.length) return [] as Array<Array<StudyHeatmapResponse['cells'][number] | null>>
  const first = new Date(`${cells[0].date}T00:00:00`)
  const offset = (first.getDay() + 6) % 7 // 周一 = 0
  const padded: Array<StudyHeatmapResponse['cells'][number] | null> = [
    ...Array.from({ length: offset }, () => null),
    ...cells
  ]
  while (padded.length % 7 !== 0) padded.push(null)
  // 每 7 天切成一列（一列 = 一周，自上而下 周一→周日）
  const weeks: Array<Array<StudyHeatmapResponse['cells'][number] | null>> = []
  for (let i = 0; i < padded.length; i += 7) weeks.push(padded.slice(i, i + 7))
  return weeks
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
        <span>活跃 <strong>{{ data.activeDays }}</strong> 天</span>
        <span>当前连续 <strong>{{ data.currentStreak }}</strong> 天</span>
        <span>最长连续 <strong>{{ data.longestStreak }}</strong> 天</span>
      </div>
    </div>

    <p v-if="error" class="field-caption">{{ error }}</p>
    <div v-else class="heatmap-wrap">
      <div class="heatmap-grid">
        <div v-for="(week, wi) in grid" :key="wi" class="heatmap-col">
          <span
            v-for="(cell, ci) in week"
            :key="ci"
            class="heatmap-cell"
            :class="cell ? `lv-${cell.level}` : 'lv-empty'"
            :title="cell ? `${cell.date} · ${cell.count} 次（${LEVEL_LABEL[cell.level]}）` : ''"
          />
        </div>
      </div>
      <div class="heatmap-legend">
        <span class="field-caption">少</span>
        <span v-for="lv in [0, 1, 2, 3, 4]" :key="lv" class="heatmap-cell" :class="`lv-${lv}`" />
        <span class="field-caption">多</span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.heatmap-card :deep(.panel-head) {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.heatmap-card :deep(.panel-title) {
  font-size: 16px;
  font-weight: 600;
  margin: 0;
}
.heatmap-card :deep(.panel-desc) {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.heatmap-card .panel-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.heatmap-card .panel-head > div:first-child { min-width: 260px; }
.heatmap-stats {
  display: flex;
  gap: 16px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.heatmap-stats strong {
  color: var(--el-text-color-primary);
  font-size: 14px;
}
.heatmap-wrap {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
  overflow-x: auto;
  padding: 4px 0 2px;
}
.heatmap-grid {
  display: flex;
  gap: 4px;
}
.heatmap-col {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.heatmap-cell {
  width: 12px;
  height: 12px;
  border-radius: 3px;
  background: var(--el-fill-color-lighter);
}
.lv-empty { background: transparent; }
.lv-0 { background: var(--el-fill-color); }
.lv-1 { background: #d8e6d5; }
.lv-2 { background: #a9cba8; }
.lv-3 { background: #6ea86f; }
.lv-4 { background: #3f7d46; }
.heatmap-legend {
  display: flex;
  align-items: center;
  gap: 4px;
}
</style>
