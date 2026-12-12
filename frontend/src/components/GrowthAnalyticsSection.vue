<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import echarts, { type EChartsType } from '@/utils/echarts'
import { AlertTriangle, CheckCircle2, Flame, Sparkles, TrendingUp } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { ExamComparisonResponse, StudyHeatmapCell, StudyHeatmapResponse } from '@/types/domain'

const props = defineProps<{
  subject: string
}>()

const loading = ref(false)
const comparison = ref<ExamComparisonResponse | null>(null)
const heatmap = ref<StudyHeatmapResponse | null>(null)
const hoveredCell = ref<StudyHeatmapCell | null>(null)

const chartRef = ref<HTMLElement | null>(null)
let chart: EChartsType | null = null

const growthVelocityLabel = computed(() => {
  const v = comparison.value?.summary.growthVelocity
  if (typeof v === 'string') return v
  if (typeof v === 'number') {
    const pct = Math.round(v * 1000) / 10
    if (pct >= 3) return `稳步上升（+${pct}%/卷）`
    if (pct > 0) return `小幅提升（+${pct}%/卷）`
    if (pct < 0) return `阶段回落（${pct}%/卷）`
    return '平台攻坚期'
  }
  return '平台攻坚期'
})

const heatmapWeeks = computed<StudyHeatmapCell[][]>(() => {
  const cells = heatmap.value?.cells || []
  const weeks: StudyHeatmapCell[][] = []
  for (let i = 0; i < cells.length; i += 7) {
    weeks.push(cells.slice(i, i + 7))
  }
  return weeks
})

function renderCompareChart() {
  if (!chartRef.value || !comparison.value?.exams.length) return
  if (!chart) chart = echarts.init(chartRef.value)
  const exams = comparison.value.exams
  chart.setOption({
    tooltip: { trigger: 'axis' },
    // 窄屏下顶部右侧图例会顶到画布边缘，改为底部居中并缩小字号
    legend: {
      bottom: 0,
      left: 'center',
      itemWidth: 14,
      itemGap: 12,
      textStyle: { fontSize: 11, color: '#52525B' }
    },
    grid: { top: 34, right: 40, bottom: 46, left: 44 },
    xAxis: {
      type: 'category',
      data: exams.map((e) => (e.title.length > 10 ? `${e.title.slice(0, 10)}…` : e.title)),
      axisLine: { lineStyle: { color: '#E4E4E7' } },
      // 窄屏下旋转标签会压到图例，改为固定宽度截断，悬停 tooltip 仍显示完整卷名
      axisLabel: {
        interval: 0,
        fontSize: 9,
        width: 56,
        overflow: 'truncate',
        color: '#52525B'
      }
    },
    yAxis: [
      {
        type: 'value',
        name: '正确率%',
        min: 0,
        max: 100,
        axisLabel: { formatter: '{value}%', color: '#71717A', fontSize: 11 },
        splitLine: { lineStyle: { color: '#F4F4F5', type: 'dashed' } }
      },
      {
        type: 'value',
        name: '掌握度%',
        min: 0,
        max: 100,
        axisLabel: { formatter: '{value}%', color: '#71717A', fontSize: 11 },
        splitLine: { show: false }
      }
    ],
    series: [
      {
        name: '试卷正确率',
        type: 'bar',
        barMaxWidth: 28,
        itemStyle: { color: 'rgba(44, 44, 47, 0.16)', borderColor: '#2C2C2F', borderWidth: 1, borderRadius: [4, 4, 0, 0] },
        data: exams.map((e) => e.accuracyRate)
      },
      {
        name: '综合掌握度',
        type: 'line',
        yAxisIndex: 1,
        smooth: 0.25,
        symbolSize: 8,
        lineStyle: { width: 2.5, color: '#18181B' },
        itemStyle: { color: '#18181B' },
        data: exams.map((e) => Math.round(e.avgMastery * 100))
      }
    ]
  })
}

async function loadData() {
  loading.value = true
  try {
    const [cmp, hm] = await Promise.all([
      api.getExamComparison(props.subject).catch(() => null),
      api.getStudyHeatmap(90).catch(() => null)
    ])
    comparison.value = cmp
    heatmap.value = hm
    await nextTick()
    renderCompareChart()
  } finally {
    loading.value = false
  }
}

function handleResize() {
  chart?.resize()
}

watch(() => props.subject, loadData)
onMounted(() => {
  void loadData()
  window.addEventListener('resize', handleResize)
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
})
</script>

<template>
  <div class="growth-wrap" v-loading="loading">
    <!-- 90 天学习贡献热力图 -->
    <section v-if="heatmap" class="paper-card heatmap-card">
      <div class="card-head">
        <div>
          <h2 class="editorial-title card-title">
            <Flame :size="15" />近 {{ heatmap.days }} 天学习贡献热力图
          </h2>
          <p class="card-sub">聚合试卷解析、FSRS 复习、掌握度快照、7 日打卡与苏格拉底多轮追问的真实学习轨迹</p>
        </div>
        <div class="hm-stats num-tabular">
          <span>总事件 <strong>{{ heatmap.totalEvents }}</strong></span>
          <span>活跃 <strong>{{ heatmap.activeDays }}</strong> 天</span>
          <span>当前连击 <strong>{{ heatmap.currentStreak }}</strong> 天</span>
          <span>最长连击 <strong>{{ heatmap.longestStreak }}</strong> 天</span>
        </div>
      </div>

      <div class="hm-grid-wrap">
        <div class="hm-grid">
          <div v-for="(week, wi) in heatmapWeeks" :key="wi" class="hm-col">
            <div
              v-for="cell in week"
              :key="cell.date"
              class="hm-cell"
              :class="`lv-${cell.level}`"
              :title="`${cell.date}：${cell.count} 次学习事件（试卷 ${cell.breakdown.tasks} / 复习 ${cell.breakdown.reviews} / 打卡 ${cell.breakdown.checkins} / 苏格拉底 ${cell.breakdown.socratic}）`"
              @mouseenter="hoveredCell = cell"
              @mouseleave="hoveredCell = null"
            />
          </div>
        </div>
      </div>

      <div class="hm-footer">
        <span class="hm-hover-tip num-tabular">
          <template v-if="hoveredCell">
            {{ hoveredCell.date }} · 共 {{ hoveredCell.count }} 次活动（试卷 {{ hoveredCell.breakdown.tasks }} / 复习
            {{ hoveredCell.breakdown.reviews }} / 快照 {{ hoveredCell.breakdown.snapshots }} / 打卡
            {{ hoveredCell.breakdown.checkins }} / 苏格拉底 {{ hoveredCell.breakdown.socratic }}）
          </template>
          <template v-else>悬停任意色块查看当日各维度学习贡献明细</template>
        </span>
        <div class="hm-legend">
          <span>少</span>
          <i class="hm-cell lv-0" />
          <i class="hm-cell lv-1" />
          <i class="hm-cell lv-2" />
          <i class="hm-cell lv-3" />
          <i class="hm-cell lv-4" />
          <span>多</span>
        </div>
      </div>
    </section>

    <!-- 多份试卷横向成长对比 + AI 考前冲刺教练 -->
    <section v-if="comparison && comparison.exams.length" class="paper-card compare-card">
      <div class="card-head">
        <div>
          <h2 class="editorial-title card-title">
            <TrendingUp :size="15" />多份试卷横向成长对比与考前冲刺归因
          </h2>
          <p class="card-sub">
            共 {{ comparison.examCount }} 份归档试卷 · 成长态势：{{ growthVelocityLabel }} · 最佳卷：{{
              comparison.summary.bestExamTitle
            }}
          </p>
        </div>
        <div class="delta-badges num-tabular">
          <span class="delta-pill" :class="{ pos: comparison.summary.accuracyDelta >= 0 }">
            正确率变化 {{ comparison.summary.accuracyDelta >= 0 ? '+' : '' }}{{ comparison.summary.accuracyDelta }}%
          </span>
          <span class="delta-pill" :class="{ pos: comparison.summary.avgMasteryDelta >= 0 }">
            掌握度变化 {{ comparison.summary.avgMasteryDelta >= 0 ? '+' : ''
            }}{{ Math.round(comparison.summary.avgMasteryDelta * 100) }}%
          </span>
        </div>
      </div>

      <div ref="chartRef" class="compare-chart" />

      <div class="kp-split">
        <div class="kp-box">
          <div class="kp-box-head kp-box-head--ok">
            <CheckCircle2 :size="14" />已攻克历史失分点（{{ comparison.conqueredKps.length }}）
          </div>
          <div v-if="comparison.conqueredKps.length" class="kp-list">
            <div v-for="c in comparison.conqueredKps" :key="c.kpCode" class="kp-row num-tabular">
              <div>
                <strong>{{ c.kpName }}</strong>
                <span class="kp-sub">{{ c.kpCode }}</span>
              </div>
              <span class="gain-tag">
                {{ Math.round(c.firstMastery * 100) }}% → {{ Math.round(c.latestMastery * 100) }}% (+{{
                  Math.round(c.gain * 100)
                }}%)
              </span>
            </div>
          </div>
          <div v-else class="kp-empty">持续上传阶段试卷后将自动识别已攻克考点。</div>
        </div>

        <div class="kp-box">
          <div class="kp-box-head kp-box-head--warn">
            <AlertTriangle :size="14" />反复暴露顽固盲点（{{ comparison.recurringWeakKps.length }}）
          </div>
          <div v-if="comparison.recurringWeakKps.length" class="kp-list">
            <div v-for="w in comparison.recurringWeakKps" :key="w.kpCode" class="kp-row num-tabular">
              <div>
                <strong>{{ w.kpName }}</strong>
                <span class="kp-sub">{{ w.kpCode }}</span>
              </div>
              <span class="risk-tag">出现 {{ w.appearances }} 次 · 掌握度 {{ Math.round(w.latestMastery * 100) }}%</span>
            </div>
          </div>
          <div v-else class="kp-empty">当前暂无反复失分的顽固盲点。</div>
        </div>
      </div>

      <div v-if="comparison.coachReport" class="coach-box">
        <div class="coach-top">
          <div class="coach-title">
            <Sparkles :size="14" />AI 跨卷考前冲刺教练：{{ comparison.coachReport.headline }}
          </div>
          <span class="gain-range num-tabular">预计提分空间 {{ comparison.coachReport.predictedGainRange }}</span>
        </div>
        <ul class="checklist">
          <li v-for="(item, idx) in comparison.coachReport.examDayChecklist" :key="idx">
            {{ item }}
          </li>
        </ul>
      </div>
    </section>
  </div>
</template>

<style scoped>
.growth-wrap {
  display: flex;
  flex-direction: column;
  gap: 30px;
  margin-top: 34px;
  min-width: 0;
}

/* 与看板其他区带同构：一条墨线起头，不再单独套卡片；内边距保证文字不贴边 */
.heatmap-card,
.compare-card {
  padding: 16px 16px 4px;
  border-top: 1.5px solid var(--ink-primary);
  border-radius: 0;
  background: transparent;
  box-shadow: none;
  min-width: 0;
  max-width: 100%;
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
  row-gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}

.card-head > div:first-child {
  min-width: 0;
  flex: 1 1 260px;
}

.card-title {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  margin: 0;
  font-size: 16px;
  line-height: 1.4;
  min-width: 0;
}

.card-sub {
  margin: 4px 0 0;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--ink-muted);
  overflow-wrap: anywhere;
}

.hm-stats {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 14px;
  font-size: 12px;
  color: var(--ink-secondary);
}

.hm-stats strong {
  color: var(--ink-primary);
}

.hm-grid-wrap {
  overflow-x: auto;
  padding: 4px 0;
}

.hm-grid {
  display: flex;
  gap: 5px;
}

.hm-col {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.hm-cell {
  width: 14px;
  height: 14px;
  border-radius: 3px;
  display: inline-block;
  border: 1px solid rgba(24, 24, 27, 0.05);
  transition: transform 0.12s ease;
}

.hm-cell:hover {
  transform: scale(1.18);
}

.lv-0 {
  background: #f4f4f5;
}
.lv-1 {
  background: #e0e7ff;
}
.lv-2 {
  background: #a5b4fc;
}
.lv-3 {
  background: #6366f1;
}
.lv-4 {
  background: #312e81;
}

.hm-footer {
  margin-top: 10px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.hm-legend {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.delta-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.delta-pill {
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  color: var(--ink-secondary);
}

.delta-pill.pos {
  border-color: var(--jade-border);
  background: var(--jade-soft);
  color: var(--jade);
}

.compare-chart {
  width: 100%;
  height: 250px;
}

.kp-split {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-top: 14px;
}

@media (max-width: 900px) {
  .kp-split {
    grid-template-columns: 1fr;
  }
}

.kp-box {
  padding: 14px 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  min-width: 0;
}

.kp-box-head {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 700;
  line-height: 1.5;
  margin-bottom: 10px;
}

.kp-box-head--ok {
  color: var(--jade);
}

.kp-box-head--warn {
  color: var(--vermilion);
}

.kp-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.kp-row {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-start;
  gap: 6px 8px;
  font-size: 12.5px;
  line-height: 1.55;
  padding: 8px 12px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 6px;
  min-width: 0;
}

.kp-row > div {
  min-width: 0;
  flex: 1 1 55%;
  overflow-wrap: anywhere;
}

.kp-sub {
  margin-left: 6px;
  font-size: 11px;
  font-family: var(--font-mono);
  color: var(--ink-muted);
  display: inline-block;
  overflow-wrap: anywhere;
}

.gain-tag {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--jade);
  white-space: nowrap;
  margin-left: auto;
}

.risk-tag {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--vermilion);
  white-space: nowrap;
  margin-left: auto;
}

.kp-empty {
  font-size: 12px;
  color: var(--ink-muted);
}

.coach-box {
  margin-top: 14px;
  padding: 14px 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  min-width: 0;
}

.coach-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px 10px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}

.coach-title {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 13.5px;
  font-weight: 700;
  line-height: 1.55;
  color: var(--ink-primary);
  min-width: 0;
  overflow-wrap: anywhere;
}

.gain-range {
  font-size: 12px;
  font-weight: 700;
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
}

.checklist {
  margin: 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 12.5px;
  color: var(--ink-secondary);
  line-height: 1.55;
  overflow-wrap: anywhere;
}

@media (max-width: 560px) {
  .heatmap-card,
  .compare-card {
    padding: 14px 14px 4px;
  }

  .kp-box,
  .coach-box {
    padding: 12px 14px;
  }

  .kp-row {
    padding: 8px 10px;
  }

  .hm-stats {
    gap: 6px 12px;
  }
}
</style>
