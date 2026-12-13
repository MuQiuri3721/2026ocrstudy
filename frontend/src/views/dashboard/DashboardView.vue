<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import echarts, { type EChartsType } from '@/utils/echarts'
import { ArrowRight, Clock3, FileText, FileUp, GitBranch } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { KpPrediction, KpPredictionItem, LearnerProfileOverview, MasteryOverview, MasteryTrendPoint, PrerequisiteGraph as PrereqGraphData, WhatIfResult } from '@/types/domain'
import { useSubjectStore } from '@/stores/subject'
import MathText from '@/components/MathText.vue'
import PrerequisiteGraph from '@/components/PrerequisiteGraph.vue'
import GrowthAnalyticsSection from '@/components/GrowthAnalyticsSection.vue'
const PracticeSheetDrawer = defineAsyncComponent(() => import('@/components/PracticeSheetDrawer.vue'))

const router = useRouter()
const subjectStore = useSubjectStore()
const loading = ref(true)
const overview = ref<MasteryOverview | null>(null)
const trend = ref<MasteryTrendPoint[]>([])
const profile = ref<LearnerProfileOverview | null>(null)

// P1-5 / P2-6：可校准预测 + What-if 沙盘（从夜色版回迁，样式改用纸墨 token）
const prediction = ref<KpPrediction | null>(null)
const whatIf = ref<WhatIfResult | null>(null)
const whatIfCode = ref('')
const whatIfLoading = ref(false)

const pct = (v: number | null | undefined) => `${Math.round((v ?? 0) * 1000) / 10}%`

const intervalStyle = (item: KpPredictionItem) => ({
  left: `${Math.max(0, Math.min(100, item.lower * 100))}%`,
  width: `${Math.max(1, Math.min(100, (item.upper - item.lower) * 100))}%`
})

async function loadPrediction() {
  try {
    prediction.value = await api.getPrediction(subjectStore.activeSubject)
  } catch {
    prediction.value = null
  }
}

async function selectPrediction(item: KpPredictionItem) {
  if (whatIfCode.value === item.kpCode) {
    whatIfCode.value = ''
    whatIf.value = null
    return
  }
  whatIfCode.value = item.kpCode
  whatIfLoading.value = true
  try {
    whatIf.value = await api.getWhatIf(item.kpCode)
  } catch {
    whatIf.value = null
  } finally {
    whatIfLoading.value = false
  }
}

const todayLabel = computed(() => {
  const now = new Date()
  const weekday = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][now.getDay()]
  return `${now.getMonth() + 1} 月 ${now.getDate()} 日 · ${weekday}`
})

const topTarget = computed(() => overview.value?.weakTopList?.[0] ?? null)

const todayPlan = computed(() => profile.value?.studyPlan?.[0] ?? null)
const todayPlanChecked = computed(() => {
  const day = todayPlan.value?.day
  return day ? Boolean(profile.value?.planCheckins?.[day]) : false
})

const todayEvents = ref(0)

const masteryDelta = computed(() => {
  const points = trend.value
  if (points.length < 2) return null
  const last = points[points.length - 1].overall
  const prev = points[points.length - 2].overall
  return Math.round((last - prev) * 1000) / 10
})

function localDateKey(date = new Date()): string {
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${m}-${d}`
}

/**
 * 热力图的“今天”在不同实现里可能用本地日期或 UTC 日期（演示数据用 UTC），
 * 这里三种方式依次兜底，避免凌晨时段取不到当天格子。
 */
function pickTodayCell(cells: Array<{ date: string; count: number }> | undefined): number {
  if (!cells?.length) return 0
  const local = localDateKey()
  const utc = new Date().toISOString().slice(0, 10)
  const hit = cells.find((c) => c.date === local) || cells.find((c) => c.date === utc)
  if (hit) return hit.count
  return cells[cells.length - 1].count
}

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

let barChart: EChartsType | null = null
let pieChart: EChartsType | null = null
let lineChart: EChartsType | null = null

function renderCharts() {
  if (!overview.value) return

  if (barRef.value) {
    if (!barChart) barChart = echarts.init(barRef.value)
    barChart.clear()
    const chapters = overview.value.chapterDistribution
    barChart.setOption({
      grid: { top: 14, right: 38, bottom: 24, left: 16, containLabel: true },
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: (v: unknown) => `${Math.round(Number(v) * 100)}%` },
      xAxis: {
        type: 'value',
        max: 1,
        axisLabel: { formatter: (v: number) => `${Math.round(v * 100)}%`, color: '#6E6D68', fontSize: 11 },
        splitLine: { lineStyle: { color: '#E7E6E1', type: 'dashed' } }
      },
      yAxis: {
        type: 'category',
        data: chapters.map((c) => c.chapter),
        axisLine: { lineStyle: { color: '#D6D5CF' } },
        axisLabel: { color: '#17181A', fontSize: 12 }
      },
      series: [
        {
          type: 'bar',
          barWidth: 16,
          data: chapters.map((c) => ({
            value: c.mastery,
            itemStyle: {
              borderRadius: [0, 6, 6, 0],
              color: c.mastery < 0.5 ? '#B42318' : c.mastery < 0.7 ? '#B54708' : '#2C2C2F'
            }
          })),
          label: {
            show: true,
            position: 'right',
            formatter: (p: { value: number }) => `${Math.round(p.value * 100)}%`,
            color: '#4A4A4C',
            fontSize: 11,
            fontFamily: 'Consolas, monospace'
          }
        }
      ]
    })
  }

  if (pieRef.value) {
    if (!pieChart) pieChart = echarts.init(pieRef.value)
    pieChart.clear()
    const errs = overview.value.errorTypeDistribution
    pieChart.setOption({
      tooltip: { trigger: 'item', formatter: '{b}：{c} 题 ({d}%)' },
      legend: { bottom: 0, textStyle: { color: '#4A4A4C', fontSize: 12 }, itemWidth: 10, itemHeight: 10 },
      color: ['#B42318', '#2C2C2F', '#B54708', '#067647'],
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
    if (!lineChart) lineChart = echarts.init(lineRef.value)
    lineChart.clear()
    const seriesNames = Object.keys(trend.value[0].series)
    const palette = ['#B42318', '#B54708', '#2C2C2F', '#067647']
    lineChart.setOption({
      tooltip: { trigger: 'axis', valueFormatter: (v: unknown) => `${Math.round(Number(v) * 100)}%` },
      legend: { top: 0, right: 0, textStyle: { color: '#4A4A4C', fontSize: 12 } },
      grid: { top: 40, right: 20, bottom: 48, left: 48 },
      xAxis: {
        type: 'category',
        data: trend.value.map((p) => `${p.date}\n${p.label}`),
        axisLine: { lineStyle: { color: '#D6D5CF' } },
        axisLabel: { color: '#6E6D68', fontSize: 11, lineHeight: 15 }
      },
      yAxis: {
        type: 'value',
        min: 0.2,
        max: 1,
        axisLabel: { formatter: (v: number) => `${Math.round(v * 100)}%`, color: '#6E6D68', fontSize: 11 },
        splitLine: { lineStyle: { color: '#E7E6E1', type: 'dashed' } }
      },
      series: [
        {
          name: '综合掌握度',
          type: 'line',
          smooth: 0.25,
          symbolSize: 8,
          lineStyle: { width: 3, color: '#17181A' },
          itemStyle: { color: '#17181A' },
          areaStyle: { color: 'rgba(23, 24, 26, 0.05)' },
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
  profile.value = null
  try {
    const sub = subjectStore.activeSubject
    const [ov, tr, hm] = await Promise.all([
      api.getMasteryOverview(sub),
      api.getMasteryTrend(sub),
      api.getStudyHeatmap(7).catch(() => null)
    ])
    overview.value = ov
    trend.value = tr
    todayEvents.value = pickTodayCell(hm?.cells)
    // 画像导师评语可能调用真实 LLM，不阻塞看板首屏；返回后仅在同一学科下回填
    void api
      .getLearnerProfile(sub)
      .then((prof) => {
        if (subjectStore.activeSubject === sub) profile.value = prof
      })
      .catch(() => null)
  } finally {
    loading.value = false
    await nextTick()
    renderCharts()
  }
}

watch(() => subjectStore.activeSubject, loadDashboard)
watch(() => subjectStore.activeSubject, () => {
  whatIf.value = null
  whatIfCode.value = ''
  void loadPrediction()
})

onMounted(async () => {
  await loadDashboard()
  void loadPrediction()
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
        <div class="page-header__eyebrow">学情诊断 · {{ subjectStore.activeLabel }}</div>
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

    <section v-if="overview" class="today-band">
      <div class="today-head">
        <span class="today-date">{{ todayLabel }}</span>
        <span class="today-stats num-tabular">
          <span class="today-events">
            {{ todayEvents > 0 ? `今天已记录 ${todayEvents} 次学习事件` : '今天还没有学习记录' }}
          </span>
          <span
            v-if="masteryDelta !== null"
            class="today-delta"
            :class="{ 'today-delta--down': masteryDelta < 0 }"
          >
            综合掌握度 {{ masteryDelta >= 0 ? '+' : '' }}{{ masteryDelta.toFixed(1) }}%
          </span>
        </span>
      </div>
      <div class="today-grid">
        <button type="button" class="today-item" @click="router.push('/review')">
          <span class="today-no">01</span>
          <span class="today-body">
            <strong class="today-title">
              {{ overview.dueReviewCount > 0 ? `清空 ${overview.dueReviewCount} 道 FSRS 待复习` : '今日复习已清空' }}
            </strong>
            <span class="today-sub">
              {{ overview.dueReviewCount > 0 ? '按遗忘曲线排序，约 10 分钟一轮' : '可以去做 2 道同考点变式巩固' }}
            </span>
          </span>
          <ArrowRight :size="14" class="today-arrow" />
        </button>

        <button v-if="topTarget" type="button" class="today-item" @click="openKpGraph(topTarget.kpCode, topTarget.kpName)">
          <span class="today-no">02</span>
          <span class="today-body">
            <strong class="today-title">攻克「{{ topTarget.kpName }}」</strong>
            <span class="today-sub">
              掌握 {{ Math.round(topTarget.mastery * 100) }}% · 沿先修链补上游，回报最高
            </span>
          </span>
          <ArrowRight :size="14" class="today-arrow" />
        </button>

        <button v-if="todayPlan" type="button" class="today-item" @click="router.push('/profile')">
          <span class="today-no">03</span>
          <span class="today-body">
            <strong class="today-title">{{ todayPlan.day }} · {{ todayPlan.focus }}</strong>
            <span class="today-sub">
              {{ todayPlanChecked ? '已打卡，保持节奏' : `${todayPlan.estMinutes} 分钟 · ${todayPlan.targetKp}` }}
            </span>
          </span>
          <ArrowRight :size="14" class="today-arrow" />
        </button>
      </div>
    </section>

    <section v-if="overview" class="kpi-strip num-tabular">
      <div class="kpi-cell">
        <div class="kpi-label"><span class="kpi-no">01</span>综合知识点掌握度</div>
        <div class="kpi-val">
          {{ (overview.overallMastery * 100).toFixed(1) }}<span class="kpi-unit">%</span>
        </div>
        <div class="kpi-foot">
          {{
            subjectStore.activePack
              ? `${subjectStore.activePack.kpCount} 学科考点实时加权均值`
              : `${subjectStore.packs.reduce((s, p) => s + p.kpCount, 0).toLocaleString()} 多学科示范考点实时加权均值`
          }}
        </div>
      </div>

      <div class="kpi-cell">
        <div class="kpi-label"><span class="kpi-no">02</span>已归档试卷与题目</div>
        <div class="kpi-val">
          {{ overview.analyzedTasks }}<span class="kpi-unit">卷</span>
          <span class="kpi-sep">/</span>
          {{ overview.totalQuestions }}<span class="kpi-unit">题</span>
        </div>
        <div class="kpi-foot">全部经 user_id SQL 层强隔离存储</div>
      </div>

      <div class="kpi-cell">
        <div class="kpi-label"><span class="kpi-no">03</span>低置信人工校对闭环率</div>
        <div class="kpi-val">
          {{ Math.round(overview.reviewedRate * 100) }}<span class="kpi-unit">%</span>
        </div>
        <div class="kpi-foot">校对留档支持免 OCR 重新归因</div>
      </div>

      <div class="kpi-cell kpi-cell--link" @click="router.push('/review')">
        <div class="kpi-label"><span class="kpi-no">04</span>FSRS 今日待复习错题</div>
        <div class="kpi-val kpi-val--alert">
          {{ overview.dueReviewCount }}<span class="kpi-unit">题</span>
        </div>
        <div class="kpi-foot">点击进入艾宾浩斯间隔复习<span class="kpi-arrow">→</span></div>
      </div>
    </section>

    <section class="charts-row">
      <div class="chart-box">
        <div class="box-head">
          <div>
            <h2 class="editorial-title box-title">各章节掌握度分布</h2>
            <p class="box-sub">朱红（&lt;50% 高危）· 琥珀（50–70% 巩固）· 墨黑（≥70% 稳健）</p>
          </div>
        </div>
        <div ref="barRef" class="chart-canvas" />
      </div>

      <div class="chart-box">
        <div class="box-head">
          <div>
            <h2 class="editorial-title box-title">错题成因结构</h2>
            <p class="box-sub">区分概念混淆、方法缺失、审题偏差与计算失误</p>
          </div>
        </div>
        <div ref="pieRef" class="chart-canvas" />
      </div>
    </section>

    <section class="chart-box trend-box">
      <div class="box-head">
        <div>
          <h2 class="editorial-title box-title">跨次考试掌握度演进曲线（mastery_snapshot）</h2>
          <p class="box-sub">追踪近 6 次阶段性测验的综合与重点专题走势</p>
        </div>
      </div>
      <div ref="lineRef" class="chart-canvas chart-canvas--tall" />
    </section>

    <section v-if="overview" class="table-card">
      <div class="box-head">
        <div>
          <h2 class="editorial-title box-title">薄弱知识点攻克优先级 Top-6</h2>
          <p class="box-sub">按「薄弱缺口 × 考纲权重 w_k」排序，附先修有向图回溯出的上游根因</p>
        </div>
        <el-button text type="primary" @click="router.push('/task/latest')">
          查看最近一次试卷归因 <ArrowRight :size="14" style="margin-left: 4px" />
        </el-button>
      </div>

      <div class="table-scroll">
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
                      background: row.mastery < 0.5 ? '#B42318' : '#B54708'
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
      </div>
    </section>

    <section class="chart-box prediction-card">
      <div class="box-head">
        <div>
          <h2 class="editorial-title box-title">可校准预测 · 下次答对概率</h2>
          <p class="box-sub">
            不只给一个掌握度数字，还给「区间 + 把握度」；点左侧任一知识点，可模拟「把先修补到
            {{ pct(0.8) }}」后掌握度会到多少。
          </p>
        </div>
        <div v-if="prediction" class="calib-chip num-tabular" :title="prediction.calibration.note">
          <span class="calib-label">校准误差 ECE</span>
          <span class="calib-ece">{{ prediction.calibration.samples ? pct(prediction.calibration.ece) : '—' }}</span>
          <span class="calib-samples">{{ prediction.calibration.samples }} 条历史样本</span>
        </div>
      </div>

      <div v-if="prediction && prediction.items.length" class="prediction-grid">
        <ul class="prediction-list">
          <li
            v-for="item in prediction.items.slice(0, 4)"
            :key="item.kpCode"
            :class="{ active: whatIfCode === item.kpCode }"
            @click="selectPrediction(item)"
          >
            <div class="pred-head">
              <span class="pred-name">{{ item.name }}</span>
              <span class="pred-level">{{ item.level }}</span>
            </div>
            <div class="interval-track">
              <span class="interval-range" :style="intervalStyle(item)" />
              <span class="interval-dot" :style="{ left: `${Math.min(99, item.mastery * 100)}%` }" />
            </div>
            <div class="pred-meta num-tabular">
              掌握度 {{ pct(item.mastery) }} · 区间 {{ pct(item.lower) }}–{{ pct(item.upper) }} · 把握度 {{ pct(item.confidence) }}
            </div>
          </li>
        </ul>

        <div v-loading="whatIfLoading" class="whatif-panel">
          <template v-if="whatIf">
            <div class="whatif-head">
              <span class="whatif-title">{{ whatIf.name }}</span>
              <span class="whatif-gain num-tabular">+{{ pct(whatIf.gain) }}</span>
            </div>
            <div class="whatif-projection num-tabular">
              <span class="whatif-now">{{ pct(whatIf.current) }}</span>
              <ArrowRight :size="16" class="whatif-arrow" />
              <span class="whatif-after">{{ pct(whatIf.projected) }}</span>
              <span class="whatif-note">若先修补到 {{ pct(whatIf.targetLevel) }}</span>
            </div>
            <table v-if="whatIf.steps.length" class="editorial-table num-tabular whatif-table">
              <thead>
                <tr>
                  <th>先修知识点</th>
                  <th>当前</th>
                  <th>缺口</th>
                  <th style="text-align: right">预计贡献</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="step in whatIf.steps" :key="step.kpCode">
                  <td>
                    <div class="kp-name">{{ step.name }}</div>
                    <div class="kp-code">{{ step.kpCode }}</div>
                  </td>
                  <td>{{ pct(step.mastery) }}</td>
                  <td>{{ pct(step.gap) }}</td>
                  <td style="text-align: right" class="whatif-contrib">+{{ pct(step.contribution) }}</td>
                </tr>
              </tbody>
            </table>
            <p v-else class="whatif-empty-tip">该知识点的上游先修已达到目标水平，没有可再压缩的缺口。</p>
            <p class="whatif-assumption">{{ whatIf.assumption }}</p>
          </template>
          <div v-else class="whatif-placeholder">
            <GitBranch :size="18" />
            <p>点左侧任一知识点，模拟「把它的先修补到 {{ pct(0.8) }}」后，它的掌握度会到多少。</p>
            <p class="whatif-placeholder-sub">这不是重训模型，是按固定传导系数折算的可解释近似，每一步贡献都会列出来。</p>
          </div>
        </div>
      </div>
      <p v-else class="pred-empty">
        还没有足够的答题样本做校准预测。完成一次试卷归因后，这里会给出每个知识点的「区间 + 把握度」，并能模拟「把先修补到 80%」后的变化。
      </p>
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

/* 今日三件事：把“看数据”接到“下一步动作” */
.today-band {
  margin-bottom: 26px;
}

.today-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 8px;
}

.today-date {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 600;
  color: var(--ink-primary);
}

.today-hint {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.today-stats {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.today-events {
  color: var(--ink-muted);
}

.today-delta {
  padding: 1px 8px;
  border-radius: 999px;
  border: 1px solid var(--jade-border);
  background: var(--jade-soft);
  color: var(--jade);
}

.today-delta--down {
  border-color: var(--vermilion-border);
  background: var(--vermilion-soft);
  color: var(--vermilion);
}

.today-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border-top: 1.5px solid var(--ink-primary);
  border-bottom: 1px solid var(--border-hairline);
}

.today-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 14px 16px;
  border: none;
  border-left: 1px solid var(--border-hairline);
  background: transparent;
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: background-color 0.15s ease;
}

.today-item:first-child {
  border-left: none;
  padding-left: 0;
}

.today-item:hover {
  background: var(--bg-surface-muted);
}

.today-no {
  padding-top: 2px;
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-subtle);
}

.today-body {
  display: flex;
  flex: 1;
  min-width: 0;
  flex-direction: column;
  gap: 3px;
}

.today-title {
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.45;
  color: var(--ink-primary);
}

.today-sub {
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--ink-muted);
}

.today-arrow {
  margin-top: 3px;
  flex-shrink: 0;
  color: var(--ink-subtle);
}

.today-item:hover .today-arrow {
  color: var(--ink-primary);
}

/* 账本式指标条：不用卡片，以墨线与竖细分隔 */
.kpi-strip {
  display: grid;
  grid-template-columns: 1.1fr 1fr 1fr 0.9fr;
  border-top: 1.5px solid var(--ink-primary);
  border-bottom: 1px solid var(--border-hairline);
  margin-bottom: 34px;
}

.kpi-cell {
  padding: 18px 22px 16px;
  border-left: 1px solid var(--border-hairline);
}

.kpi-cell:first-child {
  padding-left: 0;
  border-left: none;
}

.kpi-cell--link {
  cursor: pointer;
  transition: background-color 0.16s ease;
}

.kpi-cell--link:hover {
  background: var(--bg-surface-muted);
}

.kpi-label {
  display: flex;
  align-items: baseline;
  gap: 7px;
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-muted);
}

.kpi-no {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-subtle);
}

.kpi-val {
  display: flex;
  align-items: baseline;
  gap: 2px;
  font-family: var(--font-serif);
  font-size: 34px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ink-primary);
  margin: 7px 0 3px;
  line-height: 1.14;
}

.kpi-unit {
  font-family: var(--font-sans);
  font-size: 13px;
  font-weight: 500;
  color: var(--ink-muted);
  margin-left: 2px;
}

.kpi-sep {
  font-family: var(--font-sans);
  font-size: 18px;
  font-weight: 400;
  color: var(--ink-subtle);
  margin: 0 7px;
}

.kpi-val--alert {
  color: var(--vermilion);
}

.kpi-arrow {
  margin-left: 4px;
  color: var(--vermilion);
}

.kpi-foot {
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--ink-subtle);
}

/* 图表区带：一条墨线起头，不再堆叠圆角卡片 */
.charts-row {
  display: grid;
  grid-template-columns: 1.45fr 1fr;
  gap: 42px;
  margin-bottom: 34px;
}

.chart-box,
.table-card {
  padding: 18px 20px 20px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 18px;
  box-shadow: 0 1px 2px rgba(23, 24, 26, 0.03);
}

.trend-box {
  margin-bottom: 34px;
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
  padding: 9px 12px 9px 0;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--ink-muted);
  border-bottom: 1px solid var(--border-strong);
  background: transparent;
}

.editorial-table td {
  padding: 11px 12px 11px 0;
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
  .today-grid {
    grid-template-columns: 1fr;
    border-bottom: none;
  }
  .today-item {
    border-left: none;
    border-bottom: 1px solid var(--border-hairline);
    padding-left: 0;
  }
  .kpi-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    border-bottom: none;
  }
  .kpi-cell {
    border-bottom: 1px solid var(--border-hairline);
  }
  .kpi-cell:nth-child(odd) {
    padding-left: 0;
    border-left: none;
  }
  .charts-row {
    grid-template-columns: 1fr;
    gap: 30px;
  }
}

/* ===== 可校准预测 / 反事实沙盘（纸墨 token） ===== */
.prediction-card {
  padding: 22px 24px 24px;
}

.calib-chip {
  display: flex;
  align-items: baseline;
  gap: 8px;
  padding: 8px 12px;
  border: 1px solid var(--border-hairline);
  border-radius: 999px;
  background: var(--bg-surface-muted);
}

.calib-label {
  font-size: 11px;
  color: var(--ink-muted);
  letter-spacing: 0.04em;
}

.calib-ece {
  font-size: 15px;
  font-weight: 600;
  color: var(--ink-primary);
}

.calib-samples {
  font-size: 11px;
  color: var(--ink-muted);
}

.pred-empty {
  margin: 14px 0 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--ink-muted);
}

.prediction-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.05fr);
  gap: 26px;
  margin-top: 16px;
}

.prediction-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
}

.prediction-list li {
  padding: 11px 12px;
  border-radius: 10px;
  cursor: pointer;
  border: 1px solid transparent;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.prediction-list li + li {
  margin-top: 2px;
}

.prediction-list li:hover,
.prediction-list li.active {
  background: var(--bg-surface-muted);
  border-color: var(--border-hairline);
}

.pred-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.pred-name {
  font-size: 13.5px;
  color: var(--ink-primary);
}

.pred-level {
  font-size: 11px;
  color: var(--ink-muted);
}

.interval-track {
  position: relative;
  height: 4px;
  margin: 9px 0 7px;
  border-radius: 999px;
  background: var(--border-hairline);
}

.interval-range {
  position: absolute;
  top: 0;
  bottom: 0;
  border-radius: 999px;
  background: rgba(23, 24, 26, 0.28);
}

.interval-dot {
  position: absolute;
  top: 50%;
  width: 8px;
  height: 8px;
  margin-left: -4px;
  border-radius: 50%;
  background: var(--ink-primary);
  transform: translateY(-50%);
}

.pred-meta {
  font-size: 11px;
  color: var(--ink-muted);
  letter-spacing: 0.01em;
}

.whatif-panel {
  border-left: 1px solid var(--border-hairline);
  padding-left: 24px;
  min-height: 220px;
}

.whatif-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.whatif-title {
  font-size: 15px;
  font-weight: 600;
}

.whatif-gain {
  font-size: 13px;
  color: var(--jade);
}

.whatif-projection {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin: 10px 0 14px;
}

.whatif-now {
  font-size: 17px;
  color: var(--ink-muted);
}

.whatif-arrow {
  color: var(--ink-muted);
}

.whatif-after {
  font-size: 21px;
  font-weight: 600;
}

.whatif-note {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.whatif-table {
  width: 100%;
}

.whatif-contrib {
  color: var(--jade);
}

.whatif-assumption {
  margin: 12px 0 0;
  font-size: 11px;
  line-height: 1.6;
  color: var(--ink-muted);
}

.whatif-empty-tip {
  margin: 4px 0 0;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.whatif-placeholder {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  color: var(--ink-muted);
}

.whatif-placeholder p {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.7;
}

.whatif-placeholder-sub {
  font-size: 11.5px;
  opacity: 0.85;
}

@media (max-width: 960px) {
  .prediction-grid {
    grid-template-columns: 1fr;
    gap: 18px;
  }

  .whatif-panel {
    border-left: none;
    padding-left: 0;
    border-top: 1px solid var(--border-hairline);
    padding-top: 16px;
  }
}
</style>
