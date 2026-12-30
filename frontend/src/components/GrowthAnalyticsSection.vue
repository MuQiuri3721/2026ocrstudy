<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { EChartsType } from '@/utils/echarts'
import { autoResize, initChart } from '@/utils/chart'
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

const heatmapWeeks = computed<Array<Array<StudyHeatmapCell | null>>>(() => {
  const cells = heatmap.value?.cells || []
  if (!cells.length) return []
  const first = new Date(`${cells[0].date}T00:00:00`)
  const offset = (first.getDay() + 6) % 7
  const padded: Array<StudyHeatmapCell | null> = [
    ...Array.from({ length: offset }, () => null),
    ...cells
  ]
  while (padded.length % 7 !== 0) padded.push(null)
  const weeks: Array<Array<StudyHeatmapCell | null>> = []
  for (let i = 0; i < padded.length; i += 7) {
    weeks.push(padded.slice(i, i + 7))
  }
  return weeks
})

const activityBreakdown = computed(() => {
  const cells = heatmap.value?.cells || []
  const sum = { tasks: 0, reviews: 0, snapshots: 0, checkins: 0, socratic: 0 }
  for (const c of cells) {
    sum.tasks += c.breakdown.tasks || 0
    sum.reviews += c.breakdown.reviews || 0
    sum.snapshots += c.breakdown.snapshots || 0
    sum.checkins += c.breakdown.checkins || 0
    sum.socratic += c.breakdown.socratic || 0
  }
  const total = Math.max(1, sum.tasks + sum.reviews + sum.snapshots + sum.checkins + sum.socratic)
  return [
    { label: '试卷解析', count: sum.tasks, pct: Math.round((sum.tasks / total) * 100), color: '#4BA3E3' },
    { label: 'FSRS 复习', count: sum.reviews, pct: Math.round((sum.reviews / total) * 100), color: '#3DA599' },
    { label: '掌握度快照', count: sum.snapshots, pct: Math.round((sum.snapshots / total) * 100), color: '#D4A24C' },
    { label: '苏格拉底追问', count: sum.socratic, pct: Math.round((sum.socratic / total) * 100), color: '#818CF8' }
  ]
})

function shortExamLabel(title: string): string {
  const clean = title.replace(/\.(pdf|png|jpg|jpeg)$/i, '')
  return clean.length > 12 ? `${clean.slice(0, 12)}…` : clean
}

function renderCompareChart() {
  if (!chartRef.value || !comparison.value?.exams.length) return
  stopObserve?.()
  stopObserve = autoResize(chartRef.value, handleResize)
  chart = initChart(chartRef.value, chart)
  const exams = comparison.value.exams
  chart.setOption({
    animationDelay: 70,
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(15, 25, 39, 0.95)',
      borderColor: '#2E4560',
      textStyle: { color: '#E8F2FC', fontSize: 12 }
    },
    legend: {
      top: 0,
      right: 0,
      itemWidth: 10,
      itemHeight: 8,
      textStyle: { color: '#93ACC6', fontSize: 11.5 }
    },
    grid: { top: 32, right: 38, bottom: 28, left: 40 },
    xAxis: {
      type: 'category',
      data: exams.map((e) => shortExamLabel(e.title)),
      axisLine: { lineStyle: { color: '#293D54' } },
      axisTick: { show: false },
      axisLabel: { color: '#93ACC6', fontSize: 11, interval: 0 }
    },
    yAxis: [
      {
        type: 'value',
        min: 0,
        max: 100,
        splitNumber: 4,
        axisLabel: { formatter: '{value}%', color: '#7390AC', fontSize: 10.5 },
        splitLine: { lineStyle: { color: 'rgba(56, 84, 114, 0.35)', type: 'dashed' } }
      },
      {
        type: 'value',
        min: 0,
        max: 100,
        splitNumber: 4,
        alignTicks: false,
        axisLabel: { formatter: '{value}%', color: '#7390AC', fontSize: 10.5 },
        splitLine: { show: false }
      }
    ],
    series: [
      {
        name: '试卷正确率',
        type: 'bar',
        barMaxWidth: 38,
        itemStyle: {
          color: 'rgba(75, 163, 227, 0.34)',
          borderColor: '#4BA3E3',
          borderWidth: 1.2,
          borderRadius: [5, 5, 0, 0]
        },
        emphasis: { itemStyle: { color: 'rgba(75, 163, 227, 0.56)' } },
        data: exams.map((e) => e.accuracyRate)
      },
      {
        name: '综合掌握度',
        type: 'line',
        yAxisIndex: 1,
        smooth: 0.25,
        showSymbol: true,
        symbolSize: 7,
        lineStyle: { width: 2.4, color: '#D4A24C' },
        itemStyle: { color: '#141E2B', borderColor: '#D4A24C', borderWidth: 2 },
        areaStyle: { color: 'rgba(212, 162, 76, 0.08)' },
        emphasis: { focus: 'series' },
        data: exams.map((e) => Math.round(e.avgMastery * 100))
      }
    ]
  })
}

let coachPollTimer: number | null = null
let coachPollCount = 0

function clearCoachPoll() {
  if (coachPollTimer !== null) {
    window.clearTimeout(coachPollTimer)
    coachPollTimer = null
  }
}

let disposed = false

async function pollCoachUpdate() {
  const reqSubject = props.subject
  try {
    const next = await api.getExamComparison(reqSubject)
    if (disposed || props.subject !== reqSubject) return
    if (next) {
      comparison.value = next
      await nextTick()
      if (disposed || props.subject !== reqSubject) return
      renderCompareChart()
      if (next.coachPending && coachPollCount < 5) {
        coachPollCount += 1
        coachPollTimer = window.setTimeout(() => { void pollCoachUpdate() }, 2500)
      }
    }
  } catch {
    // ignore background coach poll errors
  }
}

async function loadData() {
  clearCoachPoll()
  coachPollCount = 0
  loading.value = true
  const reqSubject = props.subject
  try {
    const [cmp, hm] = await Promise.all([
      api.getExamComparison(reqSubject).catch(() => null),
      api.getStudyHeatmap(90, reqSubject).catch(() => null)
    ])
    if (disposed || props.subject !== reqSubject) return
    comparison.value = cmp
    heatmap.value = hm
    await nextTick()
    if (disposed || props.subject !== reqSubject) return
    renderCompareChart()
    if (cmp?.coachPending) {
      coachPollTimer = window.setTimeout(() => { void pollCoachUpdate() }, 2500)
    }
  } finally {
    if (!disposed && props.subject === reqSubject) {
      loading.value = false
    }
  }
}

let stopObserve: (() => void) | null = null

function handleResize() {
  chart?.resize()
}

watch(() => props.subject, loadData)
onMounted(() => {
  void loadData()
  window.addEventListener('resize', handleResize)
})
onBeforeUnmount(() => {
  disposed = true
  clearCoachPoll()
  window.removeEventListener('resize', handleResize)
  stopObserve?.()
  chart?.dispose()
})
</script>

<template>
  <div class="growth-bento" v-loading="loading">
    <!-- 第一行：5:7 等高双栏（左：90天热力图 + 事件构成；右：多卷成长对比趋势图） -->
    <div class="growth-top-row" :class="{ 'is-single': !(comparison && comparison.exams.length) }">
      <section v-if="heatmap" class="sub-card heatmap-card">
        <div class="card-head">
          <div>
            <h3 class="card-title"><Flame :size="14" class="ico-blue" />近 {{ heatmap.days }} 天学习活跃轨迹</h3>
            <p class="card-sub">
              <template v-if="hoveredCell">
                {{ hoveredCell.date }} · 共 {{ hoveredCell.count }} 次（试卷 {{ hoveredCell.breakdown.tasks }} / 复习 {{ hoveredCell.breakdown.reviews }} / 追问 {{ hoveredCell.breakdown.socratic }}）
              </template>
              <template v-else>悬停色块查看当日各维度学习贡献明细</template>
            </p>
          </div>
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

        <div class="hm-kpi-strip num-tabular">
          <div class="hm-kpi"><span>总事件</span><strong>{{ heatmap.totalEvents }}</strong></div>
          <div class="hm-kpi"><span>活跃天</span><strong>{{ heatmap.activeDays }} 天</strong></div>
          <div class="hm-kpi"><span>当前连击</span><strong class="c-blue">{{ heatmap.currentStreak }} 天</strong></div>
          <div class="hm-kpi"><span>最长连击</span><strong class="c-teal">{{ heatmap.longestStreak }} 天</strong></div>
        </div>

        <div class="hm-body">
          <div class="hm-weekdays" aria-hidden="true">
            <span>一</span>
            <span>三</span>
            <span>五</span>
            <span>日</span>
          </div>
          <div class="hm-grid-wrap">
            <div class="hm-grid">
              <div v-for="(week, wi) in heatmapWeeks" :key="wi" class="hm-col">
                <template v-for="(cell, ci) in week" :key="cell ? cell.date : `pad-${wi}-${ci}`">
                  <div
                    v-if="cell"
                    class="hm-cell"
                    :class="`lv-${cell.level}`"
                    :title="`${cell.date}：${cell.count} 次学习事件`"
                    @mouseenter="hoveredCell = cell"
                    @mouseleave="hoveredCell = null"
                  />
                  <div v-else class="hm-cell lv-0" style="opacity: 0.2; pointer-events: none" />
                </template>
              </div>
            </div>
          </div>
        </div>

        <div class="breakdown-grid num-tabular">
          <div v-for="b in activityBreakdown" :key="b.label" class="bd-item">
            <div class="bd-head">
              <span>{{ b.label }}</span>
              <strong>{{ b.count }}</strong>
            </div>
            <div class="bd-track">
              <div class="bd-fill" :style="{ width: `${Math.max(6, b.pct)}%`, background: b.color }" />
            </div>
          </div>
        </div>
      </section>

      <section v-if="comparison && comparison.exams.length" class="sub-card compare-card">
        <div class="card-head">
          <div>
            <h3 class="card-title"><TrendingUp :size="14" class="ico-teal" />多份试卷横向成长对比</h3>
            <p class="card-sub">
              共 {{ comparison.examCount }} 份归档 · {{ growthVelocityLabel }} · 最佳：{{ shortExamLabel(comparison.summary.bestExamTitle) }}
            </p>
          </div>
          <div class="delta-badges num-tabular">
            <span class="delta-pill" :class="{ pos: comparison.summary.accuracyDelta >= 0 }">
              正确率 {{ comparison.summary.accuracyDelta >= 0 ? '+' : '' }}{{ comparison.summary.accuracyDelta }}%
            </span>
            <span class="delta-pill" :class="{ pos: comparison.summary.avgMasteryDelta >= 0 }">
              掌握度 {{ comparison.summary.avgMasteryDelta >= 0 ? '+' : '' }}{{ Math.round(comparison.summary.avgMasteryDelta * 100) }}%
            </span>
          </div>
        </div>

        <div ref="chartRef" class="compare-chart" />
      </section>
    </div>

    <!-- 第二行：3 列均衡归因卡（已攻克失分点 | 反复顽固盲点 | AI 考前冲刺教练） -->
    <div v-if="comparison && comparison.exams.length" class="growth-bottom-row">
      <div class="kp-box">
        <div class="kp-box-head kp-box-head--ok">
          <CheckCircle2 :size="14" />已攻克历史失分点（{{ comparison.conqueredKps.length }}）
        </div>
        <div v-if="comparison.conqueredKps.length" class="kp-list">
          <div v-for="c in comparison.conqueredKps" :key="c.kpCode" class="kp-row num-tabular">
            <div class="kp-main">
              <strong>{{ c.kpName }}</strong>
            </div>
            <span class="gain-tag">
              {{ Math.round(c.firstMastery * 100) }}% → {{ Math.round(c.latestMastery * 100) }}%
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
            <div class="kp-main">
              <strong>{{ w.kpName }}</strong>
            </div>
            <span class="risk-tag">{{ w.appearances }} 次 · {{ Math.round(w.latestMastery * 100) }}%</span>
          </div>
        </div>
        <div v-else class="kp-empty">当前暂无反复失分的顽固盲点。</div>
      </div>

      <div v-if="comparison.coachReport" class="kp-box coach-box">
        <div class="coach-top">
          <div class="kp-box-head kp-box-head--coach">
            <Sparkles :size="14" />AI 考前冲刺建议
          </div>
          <span class="gain-range num-tabular">{{ comparison.coachReport.predictedGainRange }}</span>
        </div>
        <div class="coach-headline">{{ comparison.coachReport.headline }}</div>
        <ul class="checklist">
          <li v-for="(item, idx) in comparison.coachReport.examDayChecklist.slice(0, 3)" :key="idx">
            {{ item }}
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>

<style scoped>
.growth-bento {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin-top: 10px;
}

.growth-top-row {
  display: grid;
  grid-template-columns: minmax(320px, 5fr) minmax(380px, 7fr);
  gap: 14px;
  align-items: stretch;
}

.growth-top-row.is-single {
  grid-template-columns: 1fr;
}

.growth-bottom-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  align-items: stretch;
}

.sub-card {
  display: flex;
  flex-direction: column;
  padding: 16px 18px;
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  background: rgba(18, 29, 43, 0.72);
  min-width: 0;
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px 14px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.card-head > div:first-child {
  flex: 1 1 220px;
  min-width: 0;
}

.card-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  font-size: 14.5px;
  font-weight: 700;
  color: var(--ink-primary);
}

.ico-blue { color: #4ba3e3; }
.ico-teal { color: #3da599; }

.card-sub {
  margin: 3px 0 0;
  font-size: 11.5px;
  line-height: 1.45;
  color: var(--ink-muted);
  word-break: break-word;
}

.hm-kpi-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 12px;
}

.hm-kpi {
  padding: 7px 9px;
  border-radius: 8px;
  background: rgba(13, 22, 34, 0.72);
  border: 1px solid rgba(56, 86, 118, 0.35);
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.hm-kpi span {
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.hm-kpi strong {
  font-size: 13.5px;
  color: var(--ink-primary);
}

.c-blue { color: #67beff !important; }
.c-teal { color: #54d6bc !important; }

.hm-body {
  display: flex;
  align-items: stretch;
  gap: 8px;
  margin-bottom: 14px;
}

.hm-weekdays {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 3px 0;
  font-size: 10px;
  color: var(--ink-subtle);
  flex-shrink: 0;
}

.hm-grid-wrap {
  flex: 1;
  overflow-x: auto;
}

.hm-grid {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: minmax(15px, 1fr);
  gap: 5px;
}

.hm-col {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.hm-cell {
  width: 100%;
  aspect-ratio: 1;
  min-width: 14px;
  max-width: 20px;
  border-radius: 3.5px;
  border: 1px solid rgba(124, 212, 253, 0.08);
  transition: transform 0.12s ease;
}

.hm-legend .hm-cell {
  width: 11px;
  height: 11px;
  min-width: 11px;
}

.hm-cell:hover {
  transform: scale(1.16);
}

.lv-0 { background: #152130; }
.lv-1 { background: #1c3d5e; }
.lv-2 { background: #26659e; }
.lv-3 { background: #3690da; }
.lv-4 { background: #56bdf8; }

.hm-legend {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: var(--ink-subtle);
}

.breakdown-grid {
  margin-top: auto;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px 12px;
  padding-top: 10px;
  border-top: 1px solid rgba(56, 86, 118, 0.32);
}

.bd-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.bd-head {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: var(--ink-muted);
}

.bd-head strong {
  color: var(--ink-primary);
}

.bd-track {
  height: 4px;
  border-radius: 99px;
  background: rgba(56, 86, 118, 0.28);
  overflow: hidden;
}

.bd-fill {
  height: 100%;
  border-radius: 99px;
}

.delta-badges {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  flex-shrink: 0;
  max-width: 100%;
}

.delta-pill {
  padding: 3px 9px;
  border-radius: 99px;
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  border: 1px solid rgba(217, 107, 118, 0.35);
  background: rgba(217, 107, 118, 0.12);
  color: #f09aa3;
}

.delta-pill.pos {
  border-color: rgba(61, 165, 153, 0.4);
  background: rgba(61, 165, 153, 0.14);
  color: #6ce0cc;
}

.compare-chart {
  width: 100%;
  flex: 1;
  min-height: 250px;
}

.kp-box {
  padding: 14px 16px;
  border-radius: 12px;
  border: 1px solid var(--border-hairline);
  background: rgba(18, 29, 43, 0.72);
  display: flex;
  flex-direction: column;
}

.kp-box-head {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 700;
  margin-bottom: 10px;
}

.kp-box-head--ok { color: #54d6bc; }
.kp-box-head--warn { color: #f09aa3; }
.kp-box-head--coach { color: #7cc4f5; margin-bottom: 0; }

.kp-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.kp-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 10px;
  border-radius: 8px;
  background: rgba(13, 22, 34, 0.72);
  border: 1px solid rgba(56, 86, 118, 0.32);
  font-size: 12px;
}

.kp-main {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.kp-main strong {
  color: var(--ink-primary);
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.kp-sub {
  font-size: 10.5px;
  color: var(--ink-subtle);
  font-family: var(--font-mono);
}

.gain-tag {
  font-size: 11.5px;
  font-weight: 600;
  color: #54d6bc;
  white-space: nowrap;
}

.risk-tag {
  font-size: 11.5px;
  font-weight: 600;
  color: #f09aa3;
  white-space: nowrap;
}

.kp-empty {
  font-size: 12px;
  color: var(--ink-subtle);
  padding: 8px 0;
}

.coach-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.gain-range {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 99px;
  background: rgba(75, 163, 227, 0.16);
  color: #8ccbf5;
}

.coach-headline {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
  margin-bottom: 8px;
  line-height: 1.5;
}

.checklist {
  margin: 0;
  padding-left: 16px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 12px;
  color: var(--ink-muted);
  line-height: 1.5;
}

@media (max-width: 1366px) {
  .growth-top-row {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 1100px) {
  .growth-bottom-row {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .sub-card {
    padding: 12px 13px;
  }
  .hm-kpi-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 7px;
  }
  .breakdown-grid {
    grid-template-columns: 1fr;
    gap: 8px;
  }
}
</style>
