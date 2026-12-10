<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { ArrowRight, BookOpenCheck, Clock3, FileText, FileUp, GitBranch, Target, TrendingUp } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { MasteryOverview, MasteryTrendPoint, PrerequisiteGraph as PrereqGraphData } from '@/types/domain'
import { useSubjectStore } from '@/stores/subject'
import MathText from '@/components/MathText.vue'
import PrerequisiteGraph from '@/components/PrerequisiteGraph.vue'
import GrowthAnalyticsSection from '@/components/GrowthAnalyticsSection.vue'
import PracticeSheetDrawer from '@/components/PracticeSheetDrawer.vue'

const router = useRouter()
const subjectStore = useSubjectStore()
const loading = ref(true)
const overview = ref<MasteryOverview | null>(null)
const trend = ref<MasteryTrendPoint[]>([])

const graphDialogOpen = ref(false)
const sheetOpen = ref(false)
const activeKpTitle = ref('')
const activeGraph = ref<PrereqGraphData | null>(null)
const graphLoading = ref(false)

async function openKpGraph(kpCode: string, kpName: string) {
  activeKpTitle.value = `${kpName}（${kpCode}）先修根因链`
  graphDialogOpen.value = true
  graphLoading.value = true
  try {
    activeGraph.value = await api.getKpPrerequisites(kpCode)
  } finally {
    graphLoading.value = false
  }
}

const barRef = ref<HTMLElement | null>(null)
const pieRef = ref<HTMLElement | null>(null)
const lineRef = ref<HTMLElement | null>(null)

let barChart: echarts.ECharts | null = null
let pieChart: echarts.ECharts | null = null
let lineChart: echarts.ECharts | null = null

function renderCharts() {
  if (!overview.value) return

  if (barRef.value) {
    barChart?.dispose()
    barChart = echarts.init(barRef.value)
    const chapters = overview.value.chapterDistribution
    barChart.setOption({
      grid: { top: 14, right: 38, bottom: 24, left: 16, containLabel: true },
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: (v: unknown) => `${Math.round(Number(v) * 100)}%` },
      xAxis: {
        type: 'value',
        max: 1,
        axisLabel: { formatter: (v: number) => `${Math.round(v * 100)}%`, color: '#6E7A8A', fontSize: 11 },
        splitLine: { lineStyle: { color: '#ECE8DF', type: 'dashed' } }
      },
      yAxis: {
        type: 'category',
        data: chapters.map((c) => c.chapter),
        axisLine: { lineStyle: { color: '#D3CCC0' } },
        axisLabel: { color: '#182230', fontSize: 12 }
      },
      series: [
        {
          type: 'bar',
          barWidth: 16,
          data: chapters.map((c) => ({
            value: c.mastery,
            itemStyle: {
              borderRadius: [0, 6, 6, 0],
              color: c.mastery < 0.5 ? '#E11D48' : c.mastery < 0.7 ? '#D97706' : '#4F46E5'
            }
          })),
          label: {
            show: true,
            position: 'right',
            formatter: (p: { value: number }) => `${Math.round(p.value * 100)}%`,
            color: '#475467',
            fontSize: 11,
            fontFamily: 'Consolas, monospace'
          }
        }
      ]
    })
  }

  if (pieRef.value) {
    pieChart?.dispose()
    pieChart = echarts.init(pieRef.value)
    const errs = overview.value.errorTypeDistribution
    pieChart.setOption({
      tooltip: { trigger: 'item', formatter: '{b}：{c} 题 ({d}%)' },
      legend: { bottom: 0, textStyle: { color: '#475467', fontSize: 12 }, itemWidth: 10, itemHeight: 10 },
      color: ['#E11D48', '#4F46E5', '#D97706', '#059669'],
      series: [
        {
          type: 'pie',
          radius: ['46%', '72%'],
          center: ['50%', '44%'],
          itemStyle: { borderColor: '#FFFFFF', borderWidth: 3, borderRadius: 5 },
          label: { show: false },
          data: errs.map((e) => ({ name: e.type, value: e.count }))
        }
      ]
    })
  }

  if (lineRef.value && trend.value.length) {
    lineChart?.dispose()
    lineChart = echarts.init(lineRef.value)
    const seriesNames = Object.keys(trend.value[0].series)
    const palette = ['#E11D48', '#D97706', '#4F46E5', '#059669']
    lineChart.setOption({
      tooltip: { trigger: 'axis', valueFormatter: (v: unknown) => `${Math.round(Number(v) * 100)}%` },
      legend: { top: 0, right: 0, textStyle: { color: '#3F3F46', fontSize: 12 } },
      grid: { top: 40, right: 20, bottom: 48, left: 48 },
      xAxis: {
        type: 'category',
        data: trend.value.map((p) => `${p.date}\n${p.label}`),
        axisLine: { lineStyle: { color: '#D3CCC0' } },
        axisLabel: { color: '#6E7A8A', fontSize: 11, lineHeight: 15 }
      },
      yAxis: {
        type: 'value',
        min: 0.2,
        max: 1,
        axisLabel: { formatter: (v: number) => `${Math.round(v * 100)}%`, color: '#6E7A8A', fontSize: 11 },
        splitLine: { lineStyle: { color: '#ECE8DF', type: 'dashed' } }
      },
      series: [
        {
          name: '综合掌握度',
          type: 'line',
          smooth: 0.25,
          symbolSize: 8,
          lineStyle: { width: 3, color: '#182230' },
          itemStyle: { color: '#182230' },
          areaStyle: { color: 'rgba(29, 59, 99, 0.06)' },
          data: trend.value.map((p) => p.overall)
        },
        ...seriesNames.map((name, idx) => ({
          name,
          type: 'line',
          smooth: 0.25,
          symbolSize: 6,
          lineStyle: { width: 1.8, type: idx === 0 ? 'solid' : 'dashed', color: palette[idx % palette.length] },
          itemStyle: { color: palette[idx % palette.length] },
          data: trend.value.map((p) => p.series[name])
        }))
      ]
    })
  }
}

function handleResize() {
  barChart?.resize()
  pieChart?.resize()
  lineChart?.resize()
}

async function loadDashboard() {
  loading.value = true
  try {
    const sub = subjectStore.activeSubject
    const [ov, tr] = await Promise.all([api.getMasteryOverview(sub), api.getMasteryTrend(sub)])
    overview.value = ov
    trend.value = tr
  } finally {
    loading.value = false
    await nextTick()
    renderCharts()
  }
}

watch(() => subjectStore.activeSubject, loadDashboard)

onMounted(async () => {
  await loadDashboard()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  barChart?.dispose()
  pieChart?.dispose()
  lineChart?.dispose()
})
</script>

<template>
  <div class="page-container" v-loading="loading">
    <header class="page-header">
      <div>
        <div class="page-header__eyebrow">DETERMINISTIC MASTERY ANALYTICS · {{ subjectStore.activeLabel }}</div>
        <h1 class="page-header__title">{{ subjectStore.activePack ? `${subjectStore.activePack.name}学情诊断看板` : '全学段多学科学情诊断看板' }}</h1>
        <p class="page-header__subtitle">
          基于连续得分率 + 贝叶斯冷启动平滑 + 指数滑动融合计算；可在左侧边栏一键切换初/高中与大学考研学科视角。
        </p>
      </div>
      <div class="head-btns">
        <el-button @click="sheetOpen = true">
          <FileText :size="14" style="margin-right: 5px" />纸质复习卷 / Anki
        </el-button>
        <el-button @click="router.push('/review')">
          <Clock3 :size="14" style="margin-right: 5px" />今日待复习 ({{ overview?.dueReviewCount ?? 0 }})
        </el-button>
        <el-button type="primary" @click="router.push('/upload')">
          <FileUp :size="14" style="margin-right: 5px" />上传新试卷
        </el-button>
      </div>
    </header>

    <section v-if="overview" class="kpi-grid num-tabular">
      <div class="paper-card kpi-card">
        <div class="kpi-top">
          <span>综合知识点掌握度</span>
          <TrendingUp :size="16" class="kpi-ico kpi-ico--indigo" />
        </div>
        <div class="kpi-val">{{ (overview.overallMastery * 100).toFixed(1) }}%</div>
        <div class="kpi-foot">
          {{
            subjectStore.activePack
              ? `${subjectStore.activePack.kpCount} 学科考点实时加权均值`
              : `${subjectStore.packs.reduce((s, p) => s + p.kpCount, 0).toLocaleString()} 多学科示范考点实时加权均值`
          }}
        </div>
      </div>

      <div class="paper-card kpi-card">
        <div class="kpi-top">
          <span>已归档试卷 / 题目数</span>
          <BookOpenCheck :size="16" class="kpi-ico kpi-ico--jade" />
        </div>
        <div class="kpi-val">{{ overview.analyzedTasks }} 卷 / {{ overview.totalQuestions }} 题</div>
        <div class="kpi-foot">全部经 user_id SQL 层强隔离存储</div>
      </div>

      <div class="paper-card kpi-card">
        <div class="kpi-top">
          <span>低置信人工校对闭环率</span>
          <Target :size="16" class="kpi-ico kpi-ico--amber" />
        </div>
        <div class="kpi-val">{{ Math.round(overview.reviewedRate * 100) }}%</div>
        <div class="kpi-foot">校对留档支持免 OCR 重新归因</div>
      </div>

      <div class="paper-card kpi-card kpi-card--clickable" @click="router.push('/review')">
        <div class="kpi-top">
          <span>FSRS 今日待复习错题</span>
          <Clock3 :size="16" class="kpi-ico kpi-ico--red" />
        </div>
        <div class="kpi-val kpi-val--red">{{ overview.dueReviewCount }} 题</div>
        <div class="kpi-foot">点击立即进入艾宾浩斯间隔复习 →</div>
      </div>
    </section>

    <section class="charts-row">
      <div class="paper-card chart-box">
        <div class="box-head">
          <div>
            <h2 class="editorial-title box-title">各章节掌握度分布</h2>
            <p class="box-sub">红（&lt;50% 高危）· 琥珀（50–70% 巩固）· 藏青（≥70% 稳健）</p>
          </div>
        </div>
        <div ref="barRef" class="chart-canvas" />
      </div>

      <div class="paper-card chart-box">
        <div class="box-head">
          <div>
            <h2 class="editorial-title box-title">错题成因结构</h2>
            <p class="box-sub">区分概念混淆、方法缺失、审题偏差与计算失误</p>
          </div>
        </div>
        <div ref="pieRef" class="chart-canvas" />
      </div>
    </section>

    <section class="paper-card chart-box trend-box">
      <div class="box-head">
        <div>
          <h2 class="editorial-title box-title">跨次考试掌握度演进曲线（mastery_snapshot）</h2>
          <p class="box-sub">追踪近 6 次阶段性测验的综合与重点专题走势</p>
        </div>
      </div>
      <div ref="lineRef" class="chart-canvas chart-canvas--tall" />
    </section>

    <section v-if="overview" class="paper-card table-card">
      <div class="box-head">
        <div>
          <h2 class="editorial-title box-title">薄弱知识点攻克优先级 Top-6</h2>
          <p class="box-sub">按「薄弱缺口 × 考纲权重 w_k」排序，附先修有向图回溯出的上游根因</p>
        </div>
        <el-button text type="primary" @click="router.push('/task/latest')">
          查看最近一次试卷归因 <ArrowRight :size="14" style="margin-left: 4px" />
        </el-button>
      </div>

      <table class="editorial-table num-tabular">
        <thead>
          <tr>
            <th>知识点</th>
            <th>所属章节</th>
            <th>当前掌握度</th>
            <th>考纲权重</th>
            <th>上游先修根因</th>
            <th>样本状态</th>
            <th style="text-align: right">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in overview.weakTopList" :key="row.kpCode">
            <td>
              <div class="kp-name">{{ row.kpName }}</div>
              <div class="kp-code">{{ row.kpCode }}</div>
            </td>
            <td>{{ row.chapter }}</td>
            <td>
              <div class="bar-cell">
                <div class="mini-track">
                  <div
                    class="mini-fill"
                    :style="{
                      width: `${Math.round(row.mastery * 100)}%`,
                      background: row.mastery < 0.5 ? '#C63B2B' : '#B26A0E'
                    }"
                  />
                </div>
                <strong>{{ Math.round(row.mastery * 100) }}%</strong>
              </div>
            </td>
            <td>{{ row.examWeight.toFixed(2) }}</td>
            <td><MathText :content="row.rootCauseName || '—'" /></td>
            <td>
              <span class="pill-badge" :class="row.evidenceStatus === 'sufficient' ? 'pill-badge--jade' : 'pill-badge--amber'">
                {{ row.evidenceStatus === 'sufficient' ? '样本充足' : '冷启动平滑' }}
              </span>
            </td>
            <td style="text-align: right; white-space: nowrap">
              <button type="button" class="row-link" style="margin-right: 12px" @click="openKpGraph(row.kpCode, row.kpName)">
                <GitBranch :size="12" style="vertical-align: -1px; margin-right: 3px" />先修链
              </button>
              <button type="button" class="row-link" @click="router.push('/task/latest')">定位错题</button>
            </td>
          </tr>
        </tbody>
      </table>
    </section>

    <GrowthAnalyticsSection :subject="subjectStore.activeSubject" />

    <PracticeSheetDrawer v-model="sheetOpen" :subject="subjectStore.activeSubject" />

    <el-dialog v-model="graphDialogOpen" :title="activeKpTitle" width="880px">
      <div v-loading="graphLoading">
        <PrerequisiteGraph
          v-if="activeGraph"
          :nodes="activeGraph.nodes"
          :edges="activeGraph.edges"
        />
        <div class="dialog-tip">
          沿多学科有向先修图向上 BFS（≤3 层）自动定位上游薄弱节点；建议先巩固标红「根因」节点，再回攻本题型。
        </div>
      </div>
      <template #footer>
        <el-button @click="graphDialogOpen = false">关闭</el-button>
        <el-button type="primary" @click="graphDialogOpen = false; router.push('/task/latest')">前往对应试卷归因台</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.head-btns {
  display: flex;
  gap: 8px;
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 20px;
}

.kpi-card {
  padding: 18px 20px;
}

.kpi-card--clickable {
  cursor: pointer;
}

.kpi-card--clickable:hover {
  border-color: var(--vermilion-border);
  background: #FFFCFB;
}

.kpi-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.kpi-ico--indigo { color: var(--brand-indigo); }
.kpi-ico--jade { color: var(--jade); }
.kpi-ico--amber { color: var(--amber); }
.kpi-ico--red { color: var(--vermilion); }

.kpi-val {
  font-family: var(--font-serif);
  font-size: 27px;
  font-weight: 700;
  color: var(--ink-primary);
  margin: 8px 0 4px;
  line-height: 1.2;
}

.kpi-val--red {
  color: var(--vermilion);
}

.kpi-foot {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.charts-row {
  display: grid;
  grid-template-columns: 1.45fr 1fr;
  gap: 20px;
  margin-bottom: 20px;
}

.chart-box,
.table-card {
  padding: 20px 22px;
}

.trend-box {
  margin-bottom: 20px;
}

.box-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 12px;
}

.box-title {
  margin: 0;
  font-size: 17px;
}

.box-sub {
  margin: 3px 0 0;
  font-size: 12px;
  color: var(--ink-muted);
}

.chart-canvas {
  width: 100%;
  height: 268px;
}

.chart-canvas--tall {
  height: 290px;
}

.editorial-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.editorial-table th {
  text-align: left;
  padding: 10px 12px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-muted);
  border-bottom: 1.5px solid var(--border-strong);
  background: var(--bg-surface-muted);
}

.editorial-table td {
  padding: 12px;
  border-bottom: 1px solid var(--border-hairline);
  color: var(--ink-secondary);
  vertical-align: middle;
}

.kp-name {
  font-weight: 600;
  color: var(--ink-primary);
}

.kp-code {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-subtle);
}

.bar-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.mini-track {
  width: 78px;
  height: 6px;
  border-radius: 99px;
  background: var(--bg-surface-inset);
  overflow: hidden;
}

.mini-fill {
  height: 100%;
  border-radius: 99px;
}

.row-link {
  border: none;
  background: transparent;
  color: var(--brand-indigo);
  font-weight: 600;
  font-size: 12.5px;
  cursor: pointer;
}

.row-link:hover {
  text-decoration: underline;
}

.dialog-tip {
  margin-top: 12px;
  font-size: 12.5px;
  color: var(--ink-muted);
}

@media (max-width: 900px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .charts-row {
    grid-template-columns: 1fr;
  }
}
</style>
