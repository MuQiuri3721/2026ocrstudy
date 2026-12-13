<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import type { EChartsType } from '@/utils/echarts'
import { autoResize, initChart, tooltipDot } from '@/utils/chart'
import { ArrowRight, Clock3, FileText, FileUp, GitBranch } from 'lucide-vue-next'
import { api } from '@/api/client'
import type {
  KpPrediction,
  KpPredictionItem,
  LearnerProfileOverview,
  MasteryOverview,
  MasteryTrendPoint,
  PrerequisiteGraph as PrereqGraphData,
  WhatIfResult
} from '@/types/domain'
import { useSubjectStore } from '@/stores/subject'
import MathText from '@/components/MathText.vue'
import PrerequisiteGraph from '@/components/PrerequisiteGraph.vue'
import GrowthAnalyticsSection from '@/components/GrowthAnalyticsSection.vue'
import { useCountUp, useScramble } from '@/composables/useMotion'
import OrbitRing from '@/components/design/OrbitRing.vue'
import DataWheel from '@/components/design/DataWheel.vue' 
import BendCarousel from '@/components/design/BendCarousel.vue'
import ThoughtLine from '@/components/design/ThoughtLine.vue'
import Galaxy from '@/components/design/Galaxy.vue'
import ScrollVelocity from '@/components/design/ScrollVelocity.vue'
const NIGHT = {
  ink: '#F3EFE6',
  inkSoft: '#CFCAC1',
  muted: '#8E8A83',
  subtle: '#6F6B66',
  hairline: 'rgba(243,239,230,0.10)',
  axis: '#3E3C39',
  fog: '#57544F',
  vermilion: '#E8433B',
  amber: '#E8D44D',
  jade: '#4FC3A1'
}
import StarBorder from '@/components/vue-bits/StarBorder.vue'
const PracticeSheetDrawer = defineAsyncComponent(() => import('@/components/PracticeSheetDrawer.vue'))

const router = useRouter()
const subjectStore = useSubjectStore()
const loading = ref(true)
const overview = ref<MasteryOverview | null>(null)
const trend = ref<MasteryTrendPoint[]>([])
const profile = ref<LearnerProfileOverview | null>(null)

// P1-5 / P2-6：可校准预测 + What-if 沙盘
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

/** 章节轨道：把各章掌握度绕成一个可拖动的环，替掉那块空着的副栏 */
const orbitItems = computed(() =>
  (overview.value?.chapterDistribution ?? []).slice(0, 6).map((c) => ({
    label: c.chapter,
    value: Math.round(c.mastery * 100)
  }))
)

const todayPlan = computed(() => profile.value?.studyPlan?.[0] ?? null)
const todayPlanChecked = computed(() => {
  const day = todayPlan.value?.day
  return day ? Boolean(profile.value?.planCheckins?.[day]) : false
})

const todayEvents = ref(0)

/* KPI 脚注只讲数据本身，不再讲产品实现 */
const kpCoverage = computed(() =>
  subjectStore.activePack
    ? subjectStore.activePack.kpCount
    : subjectStore.packs.reduce((s, p) => s + p.kpCount, 0)
)

const avgQuestionsPerPaper = computed(() => {
  const o = overview.value
  if (!o || !o.analyzedTasks) return '—'
  return (o.totalQuestions / o.analyzedTasks).toFixed(1)
})

const pendingReviewPct = computed(() => {
  const o = overview.value
  if (!o) return 0
  return Math.round((1 - o.reviewedRate) * 100)
})

/* KPI 数字滚动：数据到达时从 0 缓动到目标值 */
const kpiMastery = useCountUp(() => (overview.value?.overallMastery ?? 0) * 100, 900)
const kpiTasks = useCountUp(() => overview.value?.analyzedTasks ?? 0, 760)
const kpiQuestions = useCountUp(() => overview.value?.totalQuestions ?? 0, 820)
const kpiReviewed = useCountUp(() => (overview.value?.reviewedRate ?? 0) * 100, 860)
const kpiDue = useCountUp(() => overview.value?.dueReviewCount ?? 0, 700)

const pageTitle = computed(() =>
  subjectStore.activePack ? `${subjectStore.activePack.name}学情诊断` : '学情诊断'
)
const titleText = useScramble(() => pageTitle.value, 1000)

const dueSharePct = computed(() => {
  const o = overview.value
  if (!o || !o.totalQuestions) return 0
  return Math.round((o.dueReviewCount / o.totalQuestions) * 1000) / 10
})

const errorCauses = computed(() => {
  const errs = overview.value?.errorTypeDistribution ?? []
  const total = errs.reduce((s, e) => s + e.count, 0)
  return errs.map((e) => ({ ...e, pct: total ? Math.round((e.count / total) * 100) : 0 }))
})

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

const lineRef = ref<HTMLElement | null>(null)

let lineChart: EChartsType | null = null

/* 图表统一用墨黑浮签，丢掉 ECharts 默认的白底投影 tooltip */

function renderCharts() {
  if (!overview.value) return

  if (lineRef.value && trend.value.length) {
    lineChart = initChart(lineRef.value, lineChart, 'night')
    const seriesNames = Object.keys(trend.value[0].series)
    // 只给最弱的一科上朱红，其余走中性灰阶，避免调色板循环导致两条同色线
    const neutralRamp = ['#B9B4AB', '#9A958C', '#7C776F', '#5E5A54']
    // 采样点少时用符号点承托，避免折线看起来像平直插值
    const sparsePoints = trend.value.length <= 3
    const neutralDash = ['dashed', 'dotted'] as const
    const lastPoint = trend.value[trend.value.length - 1]
    const lastValue = (name: string) => Number(lastPoint?.series[name] ?? 1)
    const focusIdx = seriesNames.reduce(
      (min, name, idx) => (lastValue(name) < lastValue(seriesNames[min]) ? idx : min),
      0
    )
    let neutralStep = 0
    lineChart.setOption({
      animationDelay: 120,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'line', lineStyle: { color: NIGHT.fog, width: 1 } },
        formatter: (params: any[]) => {
          const head = String(params[0]?.axisValueLabel ?? '').replace('\n', ' · ')
          const rows = [...params].sort((a, b) => Number(b.value) - Number(a.value))
          return (
            `<div style="font-size:11px;color:${NIGHT.subtle};margin-bottom:6px">${head}</div>` +
            rows
              .map(
                (p) =>
                  `<div style="display:flex;justify-content:space-between;gap:16px;font-size:12px;line-height:1.7">` +
                  `<span>${tooltipDot(String(p.color))}${p.seriesName}</span>` +
                  `<b style="font-variant-numeric:tabular-nums">${Math.round(Number(p.value) * 100)}%</b></div>`
              )
              .join('')
          )
        }
      },
      legend: {
        top: -4,
        right: 0,
        // 考点名普遍较长，统一截断到 7 字 + 省略号，避免图例挤成一行糊字
        formatter: (name: string) => (name.length > 7 ? `${name.slice(0, 7)}…` : name),
        data: ['综合掌握度', seriesNames[focusIdx]].filter(Boolean)
      },
      grid: { top: 34, right: 34, bottom: 40, left: 42 },
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: trend.value.map((p) => `${p.date}\n${p.label}`),
        axisLabel: { fontSize: 9.5, lineHeight: 13 }
      },
      yAxis: {
        type: 'value',
        min: 0.2,
        max: 1,
        axisLabel: { formatter: (v: number) => `${Math.round(v * 100)}%` }
      },
      series: [
        {
          name: '综合掌握度',
          type: 'line',
          showSymbol: sparsePoints,
          symbolSize: 5.5,
          z: 5,
          lineStyle: { width: 2.2, color: NIGHT.ink },
          itemStyle: { color: NIGHT.ink, borderColor: '#FFFFFF', borderWidth: 1.5 },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(243,239,230,0.085)' },
                { offset: 1, color: 'rgba(243,239,230,0)' }
              ]
            }
          },
          emphasis: { focus: 'series' },
          blur: { lineStyle: { opacity: 0.16 }, itemStyle: { opacity: 0.16 }, label: { opacity: 0.15 } },
          data: trend.value.map((p) => p.overall)
        },
        ...seriesNames.map((name, idx) => {
          const focused = idx === focusIdx
          const color = focused ? NIGHT.vermilion : neutralRamp[neutralStep++ % neutralRamp.length]
          return {
            name,
            type: 'line',
            showSymbol: sparsePoints,
            symbolSize: focused ? 4.5 : 3.5,
            lineStyle: {
              width: focused ? 1.8 : 1.2,
              type: focused ? 'solid' : neutralDash[idx % neutralDash.length],
              color
            },
            itemStyle: { color, borderColor: '#FFFFFF', borderWidth: 1.2 },
            emphasis: { focus: 'series' },
            blur: { lineStyle: { opacity: 0.16 }, itemStyle: { opacity: 0.16 }, label: { opacity: 0.15 } },
            data: trend.value.map((p) => p.series[name])
          }
        })
      ]
    })
  }
}

function handleResize() {
  lineChart?.resize()
}

let stopObserve: (() => void) | null = null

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
  stopObserve = autoResize(lineRef.value, handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  stopObserve?.()
  lineChart?.dispose()
})
const chapterItems = computed(() =>
  (overview.value?.chapterDistribution ?? []).map((c) => ({
    label: c.chapter,
    value: c.mastery,
    note: `${c.questionCount} 道题`
  }))
)
// 分界线滚动文本：章节掌握度 + 一句诊断
const bandRows = computed(() => {
  const list = overview.value?.chapterDistribution ?? []
  if (!list.length) return []
  const first = list
    .map((c) => `${c.chapter} ${Math.round(c.mastery * 100)}%`)
    .join('   ')
  const weak = [...list].sort((a, b) => a.mastery - b.mastery)[0]
  const second = `最薄弱 ${weak.chapter} ${Math.round(weak.mastery * 100)}%   ${overview.value?.dueReviewCount ?? 0} 道待复习`
  return [first, second]
})
const deckSlides = computed(() => [
  { key: 'summary', label: '今日摘要', accent: '#E8433B' },
  { key: 'cause', label: '错题成因', accent: '#7C5CFF' },
  { key: 'trajectory', label: '掌握度轨迹', accent: '#E8D44D' },
  { key: 'table', label: '待攻克知识点', accent: '#4FC3A1' },
  { key: 'pred', label: '可校准预测', accent: '#F3EFE6' },
  { key: 'growth', label: '成长档案', accent: '#4FC3A1' }
])
</script>

<template>
  <div class="page-container" v-loading="loading">
    <header class="masthead">
      <div class="masthead__id">
        <span class="masthead__mark" aria-hidden="true"></span>
        <h1 class="masthead__title">{{ titleText }}</h1>
        <span class="masthead__rule" aria-hidden="true"></span>
        <span class="masthead__meta">{{ subjectStore.activeLabel }} · {{ todayLabel }}</span>
      </div>
      <div class="head-btns">
        <el-button @click="sheetOpen = true">
          <FileText :size="14" style="margin-right: 5px" />纸质复习卷 / Anki
        </el-button>
        <el-button @click="router.push('/review')">
          <Clock3 :size="14" style="margin-right: 5px" />今日待复习 ({{ overview?.dueReviewCount ?? 0 }})
        </el-button>
        <StarBorder
          as="button"
          type="button"
          class="upload-cta"
          color="#B42318"
          :duration="6"
          :thickness="1.2"
          :radius="6"
          :trail-length="0.34"
          :stars="2"
          :glow="0.5"
          sparkle
          hover="lap"
          theme="light"
          background-color="#17181A"
          text-color="#FAFAF7"
          @click="router.push('/upload')"
        >
          <FileUp :size="14" style="margin-right: 5px" />上传新试卷
        </StarBorder>
      </div>
    </header>

        <section v-if="overview" class="hero">
      <Galaxy
        class="hero__galaxy"
        :star-colors="['#f3efe6', '#e8433b', '#7c5cff', '#e8d44d']"
        :density="1.15"
        :glow-intensity="0.26"
        :star-size="0.9"
        :flare-intensity="0.8"
        :twinkle-intensity="0.55"
        :star-speed="0.34"
        :speed="0.75"
        :layers="4"
        :opacity="0.5"
        intro
      />
      <div class="hero__glow" aria-hidden="true" />

      <div class="hero__figure">
        <div class="hero__num">
          <span class="hero__ghost num-tabular" aria-hidden="true">{{ kpiMastery.toFixed(1) }}</span>
          <span class="hero__real num-tabular">{{ kpiMastery.toFixed(1) }}</span>
          <span class="hero__unit">%</span>
        </div>
        <em class="hero__cap">
          综合知识点掌握度 · 覆盖 {{ kpCoverage.toLocaleString() }} 个考点 · 已校对 {{ Math.round(kpiReviewed) }}%
        </em>
      </div>

      <div v-if="topTarget" class="stamp">
        <span class="stamp__k">本轮诊断</span>
        <span class="stamp__v">
          {{ topTarget.kpName }}
          <b>{{ Math.round(topTarget.mastery * 100) }}%</b>
        </span>
        <span v-if="errorCauses.length" class="stamp__c">错因 · {{ errorCauses[0].type }}</span>
        <button type="button" class="stamp__go" @click="router.push('/task/latest')">
          看最近一次归因 →
        </button>
      </div>

      <ul class="acts">
        <li class="acts__row acts__row--a">
          <button type="button" @click="router.push('/review')">
            <i class="acts__dot" />
            <span class="acts__t">
              {{ overview.dueReviewCount > 0 ? `清空 ${overview.dueReviewCount} 道 FSRS 待复习` : '今日复习已清空' }}
            </span>
            <span class="acts__s">
              {{ overview.dueReviewCount > 0 ? '按遗忘曲线排序，约 10 分钟一轮' : '去做 2 道同考点变式巩固' }}
            </span>
            <span class="acts__go">→</span>
          </button>
        </li>

        <li v-if="topTarget" class="acts__row acts__row--b">
          <button type="button" @click="openKpGraph(topTarget.kpCode, topTarget.kpName)">
            <i class="acts__dot acts__dot--violet" />
            <span class="acts__t">攻克「{{ topTarget.kpName }}」</span>
            <span class="acts__s">掌握 {{ Math.round(topTarget.mastery * 100) }}% · 沿先修链补上游，回报最高</span>
            <span class="acts__go">→</span>
          </button>
        </li>

        <li v-if="todayPlan" class="acts__row acts__row--c">
          <button type="button" @click="router.push('/profile')">
            <i class="acts__dot acts__dot--acid" />
            <span class="acts__t">{{ todayPlan.day }} · {{ todayPlan.focus }}</span>
            <span class="acts__s">
              {{ todayPlanChecked ? '已打卡，保持节奏' : `${todayPlan.estMinutes} 分钟 · ${todayPlan.targetKp}` }}
            </span>
            <span class="acts__go">→</span>
          </button>
        </li>
      </ul>
    </section>
    <div v-if="!overview" class="loading-line">
      <ThoughtLine
        label="正在读你的学情…"
        done-label="学情已就绪"
        :steps="['拉取掌握度快照', '聚合错题成因', '回溯先修链']"
        :working="!overview"
        :font-size="13"
        collapsible
      />
    </div>

            <section v-if="overview" class="bands">
      <ScrollVelocity
        :texts="bandRows"
        :velocity="64"
        :font-size="14"
        :font-weight="500"
        separator="·"
        fade-edges
        pause-on-hover
        outline-alternate
        :num-copies="4"
      />
    </section>
    <section v-if="overview" class="showcase">
      <header class="board__head">
        <span class="board__k">学情切片 · 整页转盘</span>
        <em>拖拽 / 滚轮 / ← → 翻页，共 {{ deckSlides.length }} 屏</em>
      </header>
      <BendCarousel :slides="deckSlides">
      <template #summary>
        <div class="slide slide--summary">
          <p class="sum__events">
            今天已记录 <b>{{ todayEvents }}</b> 次学习事件
          </p>
          <p class="sum__delta" :class="{ 'sum__delta--down': masteryDelta !== null && masteryDelta < 0 }">
            综合掌握度
            {{ masteryDelta === null ? '—' : (masteryDelta >= 0 ? '+' : '') + masteryDelta.toFixed(1) + '%' }}
          </p>
          <dl class="sum__facts">
            <div><dt>已归档试卷</dt><dd>{{ Math.round(kpiTasks) }} 卷</dd></div>
            <div><dt>累计题目</dt><dd>{{ Math.round(kpiQuestions) }} 题</dd></div>
            <div><dt>今日待复习</dt><dd class="sum__alert">{{ Math.round(kpiDue) }} 题</dd></div>
            <div><dt>低置信待复核</dt><dd>{{ pendingReviewPct }}%</dd></div>
          </dl>
        </div>
      </template>
      <template #cause>
<div class="slide causes">
      <div class="causes__main">
        <header class="board__head">
          <span class="board__k">错题成因</span>
          <em>按题量排序 · 共 {{ Math.round(kpiQuestions) }} 道</em>
        </header>
        <ol class="causes__list">
          <li v-for="cause in errorCauses" :key="cause.type">
            <b>{{ cause.type }}</b>
            <span class="causes__track"><i :style="{ width: `${Math.max(cause.pct, 2)}%` }" /></span>
            <em>{{ cause.count }} · {{ cause.pct }}%</em>
          </li>
        </ol>
      </div>

      <dl class="facts">
        <div><dt>已归档试卷</dt><dd>{{ Math.round(kpiTasks) }} 卷</dd></div>
        <div><dt>累计题目</dt><dd>{{ Math.round(kpiQuestions) }} 题</dd></div>
        <div><dt>今日待复习</dt><dd class="facts__hot">{{ Math.round(kpiDue) }} 题</dd></div>
        <div><dt>低置信待复核</dt><dd>{{ pendingReviewPct }}%</dd></div>
      </dl>
    </div>
      </template>

      <template #trajectory>
<div class="slide trajectory">
      <div class="section-label">
        <span>历次测验的掌握度轨迹</span>
        <em>实线为综合掌握度与当前最弱考点，灰线为其余考点</em>
      </div>
      <div ref="lineRef" class="chart-canvas chart-canvas--tall" />
    </div>
      </template>

      <template #table>
<div class="slide table-card">
      <div class="section-label">
        <span>待攻克知识点 Top-6</span>
        <em>按薄弱缺口 × 考纲权重排序，附先修链上游根因</em>
        <button type="button" class="section-link" @click="router.push('/task/latest')">
          查看最近一次试卷归因 <ArrowRight :size="12" style="margin-left: 3px" />
        </button>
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
    </div>
      </template>

      <template #pred>
        <div v-if="prediction && prediction.items.length" class="slide slide--pred">
        <div class="box-head">
          <div>
            <h2 class="editorial-title box-title">可校准预测 · 下次答对概率</h2>
            <p class="box-sub">
              不只给一个掌握度数字，还给「区间 + 把握度」；右侧点开可模拟「把先修补到
              {{ pct(0.8) }}」后掌握度会到多少。
            </p>
          </div>
          <div class="calib-chip num-tabular" :title="prediction.calibration.note">
            <span class="calib-label">校准误差 ECE</span>
            <span class="calib-ece">{{ prediction.calibration.samples ? pct(prediction.calibration.ece) : '—' }}</span>
            <span class="calib-samples">{{ prediction.calibration.samples }} 条历史样本</span>
          </div>
        </div>

        <div class="prediction-grid">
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
        </div>
        <div v-else class="slide slide--empty">
          <p>还没有足够的答题样本做校准预测。完成一次试卷归因后，这里会给出每个知识点的「区间 + 把握度」，并能模拟「把先修补到 80%」后的变化。</p>
        </div>
      </template>
      <template #growth>
        <div class="slide slide--growth">
          <GrowthAnalyticsSection :subject="subjectStore.activeSubject" />
        </div>
      </template>      </BendCarousel>
    </section>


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

.table-card {
  padding: 16px 0 0;
  border-top: 1.5px solid var(--ink-primary);
}

.chart-canvas {
  width: 100%;
  height: 268px;
}

.chart-canvas--tall {
  height: 290px;
}

/* 错题成因：用排序明细替掉默认甜甜圈 */
.cause-list {
  display: flex;
  flex-direction: column;
  justify-content: space-around;
  height: 268px;
  padding: 4px 0;
}

.cause-row {
  display: grid;
  grid-template-columns: 74px minmax(0, 1fr) 62px;
  align-items: center;
  gap: 12px;
}

.cause-name {
  font-size: 12.5px;
  color: var(--ink-secondary);
}

.cause-name--lead {
  color: var(--ink-primary);
  font-weight: 600;
}

.cause-track {
  height: 6px;
  border-radius: 1px;
  background: var(--bg-surface-inset);
  overflow: hidden;
}

.cause-fill {
  display: block;
  height: 100%;
  border-radius: 1px;
  background: var(--ink-subtle);
}

.cause-fill--lead {
  background: var(--vermilion);
}

.cause-num {
  text-align: right;
  font-size: 12px;
  color: var(--ink-secondary);
}

.cause-num em {
  margin-left: 5px;
  font-style: normal;
  font-size: 11px;
  color: var(--ink-subtle);
}

.cause-empty {
  margin: 0;
  padding: 60px 0;
  text-align: center;
  font-size: 12.5px;
  color: var(--ink-subtle);
}

.editorial-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.editorial-table th {
  text-align: left;
  padding: 9px 12px 9px 0;
  font-size: 11px;
  font-weight: 500;
  letter-spacing: 0.04em;
  color: var(--ink-subtle);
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
  border-radius: 1px;
  background: var(--bg-surface-inset);
  overflow: hidden;
}

.mini-fill {
  height: 100%;
  border-radius: 1px;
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

/* ============ 版式重排：报头 → 主数字 → 主栏 + 边栏 → 轨迹 → 台账 ============ */
.masthead {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 12px;
  border-bottom: 1.5px solid var(--ink-primary);
}

.masthead__id {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.masthead__mark {
  width: 5px;
  height: 5px;
  flex-shrink: 0;
  background: var(--vermilion);
}

.masthead__title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 21px;
  line-height: 1.2;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--ink-primary);
  white-space: nowrap;
}

.masthead__rule {
  width: 1px;
  height: 12px;
  flex-shrink: 0;
  background: var(--border-strong);
}

.masthead__meta {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 11.5px;
  letter-spacing: 0.02em;
  color: var(--ink-muted);
}

.lead {
  display: grid;
  grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr);
  gap: 56px;
  align-items: start;
  padding-top: 38px;
  margin-bottom: 26px;
}

.lead__value {
  font-family: var(--font-serif);
  font-size: 72px;
  line-height: 0.9;
  font-weight: 600;
  letter-spacing: -0.04em;
  color: var(--ink-primary);
  font-variant-numeric: tabular-nums;
}

.lead__unit {
  margin-left: 4px;
  font-family: var(--font-sans);
  font-size: 24px;
  font-weight: 500;
  letter-spacing: 0;
  color: var(--ink-muted);
}

.lead__meta {
  margin: 16px 0 0;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--ink-secondary);
}

.lead__note {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  margin: 0 0 46px;
  padding-top: 12px;
  border-top: 1px solid var(--border-hairline);
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.lead__delta {
  color: var(--jade);
}

.lead__delta--down {
  color: var(--vermilion);
}

.acts {
  margin: 0;
  padding: 0;
  list-style: none;
  border-top: 1px solid var(--border-hairline);
}

.acts__item {
  border-bottom: 1px solid var(--border-hairline);
}

.acts__btn {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 11px 0;
  border: 0;
  background: none;
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  color: inherit;
}

.acts__body {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.acts__title {
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--ink-primary);
}

.acts__sub {
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--ink-muted);
}

.acts__go {
  margin-left: auto;
  flex-shrink: 0;
  color: var(--ink-subtle);
  transition:
    transform 0.22s cubic-bezier(0.22, 1, 0.36, 1),
    color 0.22s ease;
}

.acts__btn:hover .acts__go {
  transform: translateX(4px);
  color: var(--vermilion);
}

.section-label {
  display: flex;
  align-items: baseline;
  gap: 10px;
  padding-bottom: 9px;
  border-bottom: 1px solid var(--border-hairline);
  margin-bottom: 15px;
}

.section-label > span {
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.01em;
  color: var(--ink-primary);
}

.section-label > em {
  margin-left: auto;
  font-style: normal;
  font-size: 11px;
  color: var(--ink-subtle);
}

.section-label > .el-button,
.section-label > .section-link {
  margin-left: 6px;
}

.section-link {
  display: inline-flex;
  align-items: center;
  padding: 0;
  border: 0;
  background: none;
  font-family: var(--font-sans);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--vermilion);
  white-space: nowrap;
  cursor: pointer;
}

.section-link:hover {
  text-decoration: underline;
}

.figure-note {
  margin: 8px 0 0;
  font-size: 10.5px;
  letter-spacing: 0.01em;
  color: var(--ink-subtle);
}

.workbench {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 272px;
  gap: 48px;
  align-items: start;
  margin-bottom: 64px;
}

.workbench__main {
  min-width: 0;
}

.workbench__aside {
  min-width: 0;
}

.workbench__aside .cause-list {
  height: auto;
  padding: 0;
  gap: 15px;
}

.workbench__aside .cause-row {
  grid-template-columns: minmax(0, 1fr) auto;
  grid-template-areas:
    'name num'
    'track track';
  row-gap: 7px;
  column-gap: 10px;
}

.workbench__aside .cause-name {
  grid-area: name;
}

.workbench__aside .cause-num {
  grid-area: num;
}

.workbench__aside .cause-track {
  grid-area: track;
}

.aside-stats {
  margin: 26px 0 0;
  padding: 0;
}

.aside-stats > div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  padding: 7px 0;
  border-bottom: 1px solid var(--border-hairline);
}

.aside-stats dt {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.aside-stats dd {
  margin: 0;
  font-size: 12.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--ink-primary);
}

.aside-stats__alert {
  color: var(--vermilion);
}

.trajectory {
  margin-right: -34px;
  margin-bottom: 56px;
}

.editorial-table tbody tr {
  transition: background-color 0.24s ease;
}

/* 载入编排：主数字与三条行动依次落下 */
.acts__item {
  animation: fade-rise 0.55s cubic-bezier(0.16, 1, 0.3, 1) both;
}

/* 主数字用纯透明度入场，避免 keyframe 的 transform 覆盖环心定位 */
.lead__figure {
  animation: core-fade 0.9s ease both;
}

@keyframes core-fade {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

.acts__item:nth-child(1) {
  animation-delay: 0.12s;
}

.acts__item:nth-child(2) {
  animation-delay: 0.2s;
}

.acts__item:nth-child(3) {
  animation-delay: 0.28s;
}

@media (max-width: 1080px) {
  .masthead {
    flex-direction: column;
    align-items: flex-start;
    gap: 12px;
  }

  .lead {
    grid-template-columns: minmax(0, 1fr);
    gap: 26px;
    margin-bottom: 52px;
  }

  .lead__value {
    font-size: 58px;
  }

  .workbench {
    grid-template-columns: minmax(0, 1fr);
    gap: 34px;
  }

  .workbench__main {
    margin-right: 0;
  }

  .trajectory {
    margin-right: 0;
  }
}
/* 主操作按钮：流光巡边 */
.upload-cta {
  height: 34px;
  padding: 0 15px;
  font-size: 13px;
  font-weight: 500;
  white-space: nowrap;
}

/* ===== 破格：墨浪横带 / 悬挂刻度 / 阶梯行动 ===== */
.wave-band {
  position: relative;
  display: flex;
  align-items: center;
  gap: 26px;
  margin: 0 -34px 64px;
  padding: 54px 34px 30px;
  min-height: 150px;
  background-color: #141416;
  background-image: url('../../assets/ink-wash.svg');
  background-size: cover;
  background-position: 46% 44%;
  -webkit-mask-image: url('../../assets/wave-edge.svg');
  mask-image: url('../../assets/wave-edge.svg');
  -webkit-mask-size: 100% 100%;
  mask-size: 100% 100%;
  -webkit-mask-repeat: no-repeat;
  mask-repeat: no-repeat;
  clip-path: polygon(0 0, 100% 0, 100% 100%, 0 87%);
  animation: band-drift 30s ease-in-out infinite alternate;
}

/* 主数字区右侧一层极淡墨迹，给纸面一点"印过"的物质感 */
.lead {
  position: relative;
}

.lead::before {
  content: '';
  position: absolute;
  right: -34px;
  top: -58px;
  width: 430px;
  height: 270px;
  background: url('../../assets/ink-wash.svg') center/cover no-repeat;
  opacity: 0.055;
  pointer-events: none;
  -webkit-mask-image: radial-gradient(closest-side, #000 12%, transparent 100%);
  mask-image: radial-gradient(closest-side, #000 12%, transparent 100%);
}

.lead__figure,
.acts {
  position: relative;
  z-index: 1;
}

@keyframes band-drift {
  from {
    background-position: 44% 40%;
  }
  to {
    background-position: 56% 62%;
  }
}

.wave-band__label {
  flex: 0 0 auto;
  align-self: stretch;
  display: flex;
  align-items: center;
  padding-left: 10px;
  border-left: 1px solid rgba(250, 250, 247, 0.22);
  writing-mode: vertical-rl;
  text-orientation: upright;
  letter-spacing: 0.24em;
  font-size: 10.5px;
  color: rgba(250, 250, 247, 0.5);
}

.wave-band__line {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 600;
  line-height: 1.5;
  letter-spacing: 0.01em;
  color: #fafaf7;
  text-wrap: balance;
}

.wave-band__num {
  margin-left: 12px;
  font-variant-numeric: tabular-nums;
  color: #f3c7c0;
}

.wave-band__line em {
  margin-left: 18px;
  font-style: normal;
  font-size: 14px;
  font-weight: 400;
  color: rgba(250, 250, 247, 0.62);
}

/* 悬挂刻度：栏目标题左端伸出一小截朱红，破掉对齐线 */
.section-label {
  position: relative;
}

.section-label::before {
  content: '';
  position: absolute;
  left: -18px;
  top: 6px;
  width: 11px;
  height: 1px;
  background: var(--vermilion);
  opacity: 0.7;
}

/* 主数字轻微出格，不贴着文字轴 */
.lead__value {
  margin-left: -6px;
}

/* 三件行动按阶梯缩进，不再是一排等宽行 */
.acts__item:nth-child(2) .acts__btn {
  padding-left: 22px;
}

.acts__item:nth-child(3) .acts__btn {
  padding-left: 44px;
}

@media (max-width: 1080px) {
  .wave-band {
    margin: 0 0 48px;
    padding: 46px 22px 24px;
  }
  .wave-band__line {
    font-size: 21px;
  }
  .acts__item:nth-child(2) .acts__btn {
    padding-left: 14px;
  }
  .acts__item:nth-child(3) .acts__btn {
    padding-left: 28px;
  }
  .section-label::before {
    display: none;
  }
}

/* 墨浪上的遮罩显影：指针经过处浮出另一层墨色（用同素材换裁切） */
.wave-band[data-spotlight]::after {
  content: '';
  position: absolute;
  inset: -6%;
  background: url('../../assets/ink-wash.svg') 42% 58% / cover no-repeat;
  transform: scale(1.12) rotate(1.5deg);
  filter: saturate(1.7) brightness(1.22) contrast(1.05);
  opacity: 0;
  transition: opacity 0.4s ease;
  pointer-events: none;
  -webkit-mask-image: radial-gradient(
    circle 240px at var(--mx, 50%) var(--my, 46%),
    #000 0%,
    rgba(0, 0, 0, 0.72) 46%,
    transparent 78%
  );
  mask-image: radial-gradient(
    circle 240px at var(--mx, 50%) var(--my, 46%),
    #000 0%,
    rgba(0, 0, 0, 0.72) 46%,
    transparent 78%
  );
}

.wave-band[data-spotlight]:hover::after {
  opacity: 1;
}

/* ===== 字体即版式：148px 主数 / 9.5px 宽字距标签 / 幽灵字 / 错位栏 ===== */
.lead__label {
  margin: 0 0 12px -4px;
  font-size: 9.5px;
  letter-spacing: 0.42em;
  color: var(--ink-muted);
}

.lead__value {
  margin-left: -12px;
  font-size: 148px;
  line-height: 0.82;
  letter-spacing: -0.05em;
}

.lead__unit {
  margin-left: 8px;
  font-size: 34px;
  letter-spacing: 0;
}

.lead__meta {
  margin: 24px 0 0 2px;
  padding-left: 0;
  border-left: none;
  max-width: 420px;
  font-size: 11.5px;
  line-height: 1.75;
  letter-spacing: 0.02em;
}

.lead__note {
  letter-spacing: 0.02em;
}

.acts {
  margin-top: -30px;
}

/* 章节轨道：把章节卡片做成绕中心数字的行星系统 */
.lead {
  grid-template-areas: none;
  grid-template-columns: 640px minmax(0, 1fr);
  column-gap: 40px;
  align-items: center;
  padding-top: 6px;
  margin-bottom: 32px;
}

.lead__system {
  position: relative;
  min-height: 316px;
  display: flex;
  align-items: center;
}

.lead__figure {
  position: absolute;
  left: 50%;
  top: 50%;
  width: min(100%, 430px);
  transform: translate(-50%, -50%);
  text-align: center;
  margin: 0;
}

.lead__figure::before {
  content: '';
  position: absolute;
  inset: -30% -14%;
  background: radial-gradient(ellipse at 50% 46%, rgba(180, 35, 24, 0.05), rgba(180, 35, 24, 0) 66%);
  pointer-events: none;
  z-index: -1;
}

.lead__label {
  margin: 0 0 6px;
}

.acts {
  grid-area: auto;
  margin-top: 0;
}

.lead__value {
  font-size: 108px;
  margin-left: 0;
  line-height: 0.94;
}

.lead__unit {
  font-size: 28px;
}

.lead__meta {
  margin: 10px auto 0;
}

.lead__note {
  justify-content: flex-start;
}

/* 中窄屏：轨道等比收缩，数字同步收小 */
@media (max-width: 1400px) {
  .lead {
    grid-template-columns: minmax(0, 1.06fr) minmax(0, 0.94fr);
    column-gap: 32px;
  }

  .lead__system {
    min-height: 316px;
  }

  .lead__value {
    font-size: 92px;
  }

  .lead__unit {
    font-size: 24px;
  }
}

/* 窄屏：收起轨道，回到「左数字 / 右行动」的排版 */
@media (max-width: 1120px) {
  .lead {
    grid-template-columns: minmax(0, 1fr) minmax(0, 0.92fr);
    column-gap: 32px;
  }

  .lead__system {
    min-height: 0;
    display: block;
  }

  .orbit {
    display: none;
  }

  .lead__figure {
    position: static;
    transform: none;
    width: auto;
    text-align: left;
    animation: fade-rise 0.55s cubic-bezier(0.16, 1, 0.3, 1) both;
  }

  .lead__note {
    justify-content: flex-start;
  }

  .lead__value {
    font-size: 96px;
  }
}

/* 收紧留白：主数字→墨带→工作台→轨迹 */
.wave-band {
  margin-bottom: 38px;
}

.workbench {
  margin-bottom: 38px;
}

.trajectory {
  margin-bottom: 34px;
}

.workbench__aside {
  margin-top: 54px;
}

.section-label > span {
  letter-spacing: 0.12em;
}

.wave-band__line {
  font-size: 30px;
}




































/* ===== 数字即仪表：字形按掌握度灌墨，下沿一条标尺 ===== */
.gauge {
  position: relative;
  display: inline-block;
  margin: 4px 0 0;
}

.gauge__num {
  display: block;
  font-family: var(--font-serif);
  font-size: clamp(52px, 6.2vw, 96px);
  font-weight: 600;
  line-height: 0.92;
  letter-spacing: -0.05em;
  white-space: nowrap;
}

.gauge__num em {
  font-size: 0.27em;
  font-style: normal;
  letter-spacing: 0;
  margin-left: 5px;
}

.gauge__num--trace {
  color: rgba(23, 24, 26, 0.085);
}

.gauge__num--solid {
  position: absolute;
  left: 0;
  top: 0;
  color: var(--ink-primary);
  clip-path: inset(calc((1 - var(--fill, 0)) * 100%) 0 0 0);
  transition: clip-path 0.8s cubic-bezier(0.22, 1, 0.36, 1);
}

.gauge__sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

.gauge__ruler {
  position: relative;
  width: min(260px, 92%);
  height: 22px;
  margin: 12px auto 0;
  border-top: 1px solid var(--border-strong);
  font-size: 9.5px;
  letter-spacing: 0.1em;
  color: var(--ink-subtle);
}

.gauge__tick {
  position: absolute;
  top: 6px;
  font-variant-numeric: tabular-nums;
}

.gauge__tick--zero {
  left: 0;
}

.gauge__tick--pass {
  left: 60%;
  transform: translateX(-50%);
  color: var(--vermilion);
}

.gauge__tick--full {
  right: 0;
}

.gauge__ruler::before {
  content: '';
  position: absolute;
  left: 60%;
  top: -5px;
  width: 1px;
  height: 9px;
  background: var(--vermilion);
  opacity: 0.6;
}

.gauge__caret {
  position: absolute;
  top: -5px;
  left: calc(var(--fill, 0) * 100%);
  width: 2px;
  height: 9px;
  background: var(--ink-primary);
  transition: left 0.8s cubic-bezier(0.22, 1, 0.36, 1);
}
/* ===== 概览舞台：行星在左，三个动作沿右半弧包围（打破行首对齐） ===== */
.lead {
  position: relative;
  display: block;
  grid-template-areas: none;
  padding-top: 6px;
  margin-bottom: 32px;
}

.lead__system {
  position: relative;
  width: 58%;
  min-height: 392px;
  display: flex;
  align-items: center;
}

.acts {
  position: absolute;
  top: 50%;
  right: 0;
  width: 40%;
  height: 392px;
  margin: 0;
  padding: 0;
  list-style: none;
  transform: translateY(-50%);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.acts__item {
  border: 0;
}

/* 上下两条向内收，中间那条顶到最右 —— 三条右缘连起来是一段右半弧 */
.acts__item:nth-child(1),
.acts__item:nth-child(3) {
  margin-right: 104px;
}

.acts__btn {
  justify-content: flex-end;
  padding: 6px 0;
  text-align: right;
  background: none;
  border: 0;
}

.acts__body {
  align-items: flex-end;
}

.acts__title,
.acts__sub {
  text-align: right;
}

.acts__btn:hover .acts__go {
  transform: translateX(3px);
  color: var(--vermilion);
}

@media (max-width: 1120px) {
  .lead__system {
    width: 100%;
    min-height: 0;
  }

  .acts {
    position: static;
    width: auto;
    height: auto;
    transform: none;
    margin-top: 24px;
    justify-content: flex-start;
  }

  .acts__item:nth-child(1),
  .acts__item:nth-child(3) {
    margin-right: 0;
  }

  .acts__btn {
    justify-content: flex-start;
    text-align: left;
  }

  .acts__body {
    align-items: flex-start;
  }

  .acts__title,
  .acts__sub {
    text-align: left;
  }
}
/* ===== 蒙版全息卡：本轮诊断 + 今天三件事 ===== */
.diagnosis {
  position: absolute;
  top: 50%;
  right: 0;
  width: 39%;
  height: 268px;
  transform: translateY(-50%);
}

.diagnosis :deep(.mcard__body) {
  padding: 25px 26px 20px;
}

.diagnosis__label {
  font-size: 10.5px;
  letter-spacing: 0.12em;
  color: var(--vermilion);
}

.diagnosis__line {
  margin: 16px 0 0;
  font-family: var(--font-serif);
  font-size: 27px;
  line-height: 1.4;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ink-primary);
}

.diagnosis__line strong {
  background-image: url('../../assets/ink-wash.svg');
  background-size: 320% 320%;
  background-position: 34% 62%;
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  -webkit-text-fill-color: transparent;
}

.diagnosis__num {
  margin-left: 8px;
  color: var(--vermilion);
  font-variant-numeric: tabular-nums;
}

.diagnosis__num em {
  font-style: normal;
  font-size: 15px;
}

.diagnosis__cause {
  margin: 10px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--ink-muted);
}

.diagnosis__go {
  margin-top: auto;
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 0 0 2px;
  border: 0;
  border-bottom: 1px solid var(--border-strong);
  background: none;
  cursor: pointer;
  font-family: var(--font-sans);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.diagnosis__go:hover {
  color: var(--vermilion);
  border-bottom-color: var(--vermilion);
}

.tri {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
  margin: 0 0 62px;
}

.tri__card {
  min-height: 138px;
}

.tri__card :deep(.mcard__ink) {
  background-position: 76% 58%;
  opacity: 0.34;
}

.tri__btn {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 7px;
  width: 100%;
  height: 100%;
  padding: 20px 22px 34px;
  background: none;
  border: 0;
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  color: inherit;
}

.tri__kicker {
  font-size: 10px;
  letter-spacing: 0.12em;
  color: var(--vermilion);
}

.tri__title {
  font-size: 15px;
  font-weight: 600;
  line-height: 1.45;
}

.tri__sub {
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--ink-muted);
}

.tri__go {
  position: absolute;
  right: 20px;
  bottom: 14px;
  color: var(--ink-subtle);
  transition:
    transform 0.25s ease,
    color 0.25s ease;
}

.tri__card:hover .tri__go {
  transform: translateX(4px);
  color: var(--vermilion);
}

@media (max-width: 1120px) {
  .diagnosis {
    position: static;
    width: auto;
    height: auto;
    transform: none;
    margin-top: 26px;
  }

  .tri {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
}

/* ============ 深夜撞色 · 概览 ============ */
.hero {
  --nv-paper: #f3efe6;
  --nv-muted: #8e8a83;
  --nv-dim: #6f6b66;
  --nv-ver: #e8433b;
  --nv-vio: #7c5cff;
  --nv-acid: #e8d44d;
  --nv-teal: #4fc3a1;
  position: relative;
  padding: 30px 0 2px;
}

.hero__glow {
  position: absolute;
  left: -170px;
  top: -130px;
  width: 780px;
  height: 640px;
  background:
    radial-gradient(circle at 38% 46%, rgba(124, 92, 255, 0.45), transparent 60%),
    radial-gradient(circle at 66% 64%, rgba(232, 67, 59, 0.4), transparent 56%);
  filter: blur(26px);
  pointer-events: none;
  z-index: 0;
}

.hero__figure {
  position: relative;
  z-index: 2;
  padding-bottom: 20px;
}

.hero__num {
  position: relative;
  display: inline-flex;
  align-items: flex-start;
}

.hero__real,
.hero__ghost {
  font-family: var(--font-serif);
  font-size: clamp(112px, 13.5vw, 184px);
  line-height: 0.8;
  letter-spacing: -0.055em;
  font-weight: 700;
}

.hero__real {
  position: relative;
  z-index: 2;
  color: var(--nv-paper);
}

.hero__ghost {
  position: absolute;
  left: 6px;
  top: 7px;
  z-index: 1;
  color: transparent;
  -webkit-text-stroke: 1px rgba(232, 67, 59, 0.6);
}

.hero__unit {
  z-index: 2;
  margin: 14px 0 0 10px;
  font-family: var(--font-serif);
  font-size: 40px;
  line-height: 1;
  color: var(--nv-ver);
}

.hero__cap {
  display: block;
  margin-top: 26px;
  font-style: normal;
  font-size: 11.5px;
  letter-spacing: 0.04em;
  color: var(--nv-muted);
}

.stamp {
  position: absolute;
  right: 0;
  top: 22px;
  z-index: 3;
  width: min(400px, 40%);
  transform: rotate(-2.4deg);
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 18px 20px 16px;
  background: var(--nv-ver);
  color: #100f12;
  box-shadow: 18px 18px 0 -6px rgba(124, 92, 255, 0.92);
}

.stamp__k {
  font-size: 10px;
  letter-spacing: 0.18em;
  color: rgba(16, 15, 18, 0.7);
}

.stamp__v {
  font-family: var(--font-serif);
  font-size: 23px;
  font-weight: 700;
  line-height: 1.3;
  letter-spacing: -0.01em;
}

.stamp__v b {
  margin-left: 2px;
  padding: 0 7px;
  background: #100f12;
  color: var(--nv-acid);
  font-size: 19px;
  font-variant-numeric: tabular-nums;
}

.stamp__c {
  font-size: 11px;
  color: rgba(16, 15, 18, 0.66);
}

.stamp__go {
  align-self: flex-start;
  margin-top: 6px;
  padding: 0;
  border: 0;
  border-bottom: 1.5px solid rgba(16, 15, 18, 0.7);
  background: none;
  font-family: inherit;
  font-size: 11.5px;
  font-weight: 700;
  color: #100f12;
  cursor: pointer;
}

.stamp__go:hover {
  color: #fff;
  border-bottom-color: #fff;
}

.acts {
  position: relative;
  top: auto;
  margin-top: 34px;
  right: auto;
  display: block;
  width: auto;
  height: auto;
  z-index: 2;
  list-style: none;
  margin: 42px 0 0;
  padding: 0;
}

.acts__row button {
  display: flex;
  align-items: baseline;
  gap: 12px;
  width: 100%;
  padding: 11px 0;
  border: 0;
  border-top: 1px solid rgba(243, 239, 230, 0.14);
  background: none;
  color: inherit;
  text-align: left;
  font-family: inherit;
  cursor: pointer;
}

.acts__row--b button {
  padding-left: 104px;
}

.acts__row--c button {
  padding-left: 38px;
}

.acts__dot {
  flex: 0 0 auto;
  width: 7px;
  height: 7px;
  transform: translateY(-2px);
  background: var(--nv-ver);
}

.acts__dot--violet {
  background: var(--nv-vio);
}

.acts__dot--acid {
  background: var(--nv-acid);
}

.acts__t {
  font-size: 16px;
  font-weight: 600;
  color: var(--nv-paper);
}

.acts__s {
  font-size: 11.5px;
  color: var(--nv-muted);
}

.acts__go {
  margin-left: auto;
  color: var(--nv-dim);
  transition:
    transform 0.22s ease,
    color 0.22s ease;
}

.acts__row button:hover .acts__t {
  color: #fff;
}

.acts__row button:hover .acts__go {
  color: var(--nv-ver);
  transform: translateX(4px);
}

.board {
  --nv-paper: #f3efe6;
  --nv-muted: #8e8a83;
  --nv-dim: #6f6b66;
  margin: 46px 0 58px;
}

.board__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 9px;
  border-bottom: 1px solid rgba(243, 239, 230, 0.14);
}

.board__k {
  font-size: 11.5px;
  letter-spacing: 0.16em;
  color: var(--nv-paper);
}

.board__head em {
  font-style: normal;
  font-size: 10.5px;
  color: var(--nv-dim);
}

.causes {
  --nv-paper: #f3efe6;
  --nv-muted: #8e8a83;
  --nv-dim: #6f6b66;
  --nv-ver: #e8433b;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 236px;
  gap: 56px;
  margin-bottom: 56px;
}

.causes__list {
  list-style: none;
  margin: 16px 0 0;
  padding: 0;
  display: grid;
  gap: 14px;
}

.causes__list li {
  display: grid;
  grid-template-columns: 92px minmax(0, 1fr) 88px;
  align-items: center;
  gap: 16px;
}

.causes__list b {
  font-size: 12px;
  font-weight: 600;
  color: var(--nv-paper);
}

.causes__track {
  height: 9px;
  background: rgba(243, 239, 230, 0.07);
}

.causes__track i {
  display: block;
  height: 100%;
  background: var(--c, var(--nv-ver));
}

.causes__list em {
  font-style: normal;
  font-size: 11px;
  text-align: right;
  color: var(--nv-muted);
  font-variant-numeric: tabular-nums;
}

.causes__list li:nth-child(1) {
  --c: #e8433b;
}

.causes__list li:nth-child(2) {
  --c: #7c5cff;
}

.causes__list li:nth-child(3) {
  --c: #e8d44d;
}

.causes__list li:nth-child(4) {
  --c: #4fc3a1;
}

.facts {
  margin: 16px 0 0;
  padding: 0;
  font-size: 11.5px;
}

.facts > div {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 0;
  border-bottom: 1px solid rgba(243, 239, 230, 0.1);
}

.facts dt {
  color: var(--nv-dim);
}

.facts dd {
  margin: 0;
  font-weight: 600;
  color: #f3efe6;
  font-variant-numeric: tabular-nums;
}

.facts__hot {
  color: #e8433b !important;
}

/* ---- 暗底下的既有区块 ---- */
.masthead {
  border-bottom-color: rgba(243, 239, 230, 0.24) !important;
}

.masthead__title {
  color: #f3efe6 !important;
}

.masthead__meta {
  color: #8e8a83 !important;
}

.masthead__rule {
  background: rgba(243, 239, 230, 0.24) !important;
}

.section-label {
  border-bottom-color: rgba(243, 239, 230, 0.16) !important;
}

.section-label span {
  color: #f3efe6 !important;
}

.section-label em {
  color: #6f6b66 !important;
}

.figure-note {
  color: #6f6b66 !important;
}

.table-card {
  background: transparent !important;
  border-top-color: rgba(243, 239, 230, 0.24) !important;
}

.editorial-table th {
  color: #6f6b66 !important;
  border-bottom-color: rgba(243, 239, 230, 0.16) !important;
}

.editorial-table td {
  color: #cfcac1 !important;
  border-bottom-color: rgba(243, 239, 230, 0.08) !important;
}

.kp-name {
  color: #f3efe6 !important;
}

.kp-code {
  color: #6f6b66 !important;
}

.mini-track {
  background: rgba(243, 239, 230, 0.1) !important;
}

.trajectory {
  margin-bottom: 52px;
}

:deep(.el-button) {
  background: transparent;
  border-color: rgba(243, 239, 230, 0.22);
  color: #f3efe6;
}

:deep(.el-button:hover) {
  border-color: rgba(243, 239, 230, 0.42);
  background: rgba(243, 239, 230, 0.06);
  color: #fff;
}

:deep(.el-button--primary) {
  background: #f3efe6;
  border-color: #f3efe6;
  color: #100f12;
}

@media (max-width: 1180px) {
  .stamp {
    position: static;
    width: auto;
    margin-top: 26px;
    transform: rotate(-1.4deg);
  }

  .causes {
    grid-template-columns: minmax(0, 1fr);
    gap: 28px;
  }

  .acts__row--b button {
    padding-left: 48px;
  }
}

/* ---- 整页转盘 + 小转盘 ---- */
.showcase {
  --nv-paper: #f3efe6;
  --nv-muted: #8e8a83;
  --nv-dim: #6f6b66;
  margin: 42px 0 30px;
}

.showcase :deep(.bc) {
  margin-top: 14px;
}

.mini {
  --nv-paper: #f3efe6;
  --nv-muted: #8e8a83;
  --nv-dim: #6f6b66;
  margin: 0 0 54px;
}

.mini :deep(.wheel) {
  height: 168px;
}

.mini :deep(.wheel__val) {
  font-size: 34px;
}

.mini :deep(.wheel__foot) {
  bottom: -4px;
}

.mini :deep(.wheel__item) {
  margin-top: -58px;
}

/* ---- 转盘片内排版 ---- */
.slide {
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
}

.slide--summary {
  justify-content: center;
  gap: 4px;
}

.sum__events {
  margin: 0;
  font-size: 14px;
  letter-spacing: 0.02em;
  color: var(--nv-muted);
}

.sum__events b {
  margin: 0 6px;
  font-family: var(--font-serif);
  font-size: 36px;
  color: var(--nv-paper);
}

.sum__delta {
  margin: 2px 0 0;
  font-family: var(--font-serif);
  font-size: 21px;
  color: var(--nv-teal);
}

.sum__delta--down {
  color: var(--nv-ver);
}

.sum__facts {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 18px;
  margin: 30px 0 0;
  padding-top: 20px;
  border-top: 1px solid rgba(243, 239, 230, 0.14);
}

.sum__facts > div {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.sum__facts dt {
  font-size: 10.5px;
  letter-spacing: 0.12em;
  color: var(--nv-muted);
}

.sum__facts dd {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 34px;
  color: var(--nv-paper);
  font-variant-numeric: tabular-nums;
}

.sum__alert {
  color: var(--nv-ver) !important;
}

.bc__body .causes,
.bc__body .table-card {
  margin: 0;
}

.bc__body .trajectory {
  margin: 0;
}

.bc__body .chart-canvas--tall {
  height: 306px;
}

.bc__body .table-scroll {
  flex: 1;
  min-height: 0;
  overflow: auto;
}

.bc__body .editorial-table {
  font-size: 12px;
}

.bc__body .editorial-table th,
.bc__body .editorial-table td {
  padding: 9px 10px;
}

.slide--growth {
  margin: -20px -28px -24px;
  padding: 16px 24px 20px;
  overflow-y: auto;
  background: #f3efe6;
  color: #17181a;
}

.loading-line {
  --nv-paper: #f3efe6;
  color: var(--nv-paper);
  margin: 26px 0 0;
}

/* 星空背景层：只在 hero 内，不吃事件 */
.hero__galaxy {
  z-index: 0;
  mask-image: linear-gradient(180deg, #000 0%, #000 62%, transparent 100%);
  -webkit-mask-image: linear-gradient(180deg, #000 0%, #000 62%, transparent 100%);
}

.hero > .hero__figure,
.hero > .acts,
.hero > .loading-line {
  position: relative;
  z-index: 2;
}

.hero > .stamp {
  z-index: 3;
}

/* 成长档案：整屏转暗 */
.slide--growth {
  background: #141317 !important;
  color: var(--nv-paper);
}

/* 星空层之下，文字必须是纸白 */
.hero {
  color: var(--nv-paper);
}

.hero :deep(.hero__figure),
.hero .hero__figure,
.hero .hero__num,
.hero .hero__num--real,
.hero .acts__title {
  color: var(--nv-paper);
}

.hero .acts__sub,
.hero .hero__cap,
.hero .hero__label {
  color: var(--nv-muted);
}

/* 分界线：滚动字带 */
.bands {
  position: relative;
  margin: 8px 0 30px;
  padding: 16px 0;
  border-top: 1px solid rgba(243, 239, 230, 0.14);
  border-bottom: 1px solid rgba(243, 239, 230, 0.14);
  color: rgba(243, 239, 230, 0.72);
  mask-image: linear-gradient(90deg, transparent, #000 6%, #000 94%, transparent);
  -webkit-mask-image: linear-gradient(90deg, transparent, #000 6%, #000 94%, transparent);
}

.bands :deep(.sv__row + .sv__row) {
  margin-top: 6px;
}
/* ===== 从 AI 侧合入：可校准预测 / 反事实沙盘 ===== */
.prediction-card { padding: 22px 24px 24px; }

.calib-chip {
  display: flex; align-items: baseline; gap: 8px;
  padding: 8px 12px; border: 1px solid var(--border-hairline); border-radius: 999px;
  background: var(--surface-sunken, #faf8f3);
}

.calib-label { font-size: 11px; color: var(--text-tertiary); letter-spacing: .04em; }

.calib-ece { font-size: 15px; font-weight: 600; color: var(--text-primary); }

.calib-samples { font-size: 11px; color: var(--text-tertiary); }

.prediction-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.05fr); gap: 26px; margin-top: 16px; }

.prediction-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; }

.prediction-list li {
  padding: 11px 12px; border-radius: 10px; cursor: pointer;
  border: 1px solid transparent; transition: background .15s ease, border-color .15s ease;
}

.prediction-list li + li { margin-top: 2px; }

.prediction-list li:hover { background: var(--surface-sunken, #faf8f3); }

.prediction-list li.active { background: var(--surface-sunken, #faf8f3); border-color: var(--border-hairline); }

.pred-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }

.pred-name { font-size: 13.5px; color: var(--text-primary); }

.pred-level { font-size: 11px; color: var(--text-tertiary); }

.interval-track { position: relative; height: 4px; margin: 9px 0 7px; border-radius: 999px; background: var(--border-hairline); }

.interval-range { position: absolute; top: 0; bottom: 0; border-radius: 999px; background: rgba(23, 23, 23, .28); }

.interval-dot { position: absolute; top: 50%; width: 8px; height: 8px; margin-left: -4px; border-radius: 50%; background: var(--text-primary); transform: translateY(-50%); }

.pred-meta { font-size: 11px; color: var(--text-tertiary); letter-spacing: .01em; }

.whatif-panel { border-left: 1px solid var(--border-hairline); padding-left: 24px; min-height: 220px; }

.whatif-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }

.whatif-title { font-size: 15px; font-weight: 600; }

.whatif-gain { font-size: 13px; color: var(--accent, #2f6b4f); }

.whatif-projection { display: flex; align-items: baseline; gap: 10px; margin: 10px 0 14px; }

.whatif-now { font-size: 17px; color: var(--text-tertiary); }

.whatif-arrow { color: var(--text-tertiary); }

.whatif-after { font-size: 21px; font-weight: 600; }

.whatif-note { font-size: 11.5px; color: var(--text-tertiary); }

.whatif-table { width: 100%; }

.whatif-contrib { color: var(--accent, #2f6b4f); }

.whatif-assumption { margin: 12px 0 0; font-size: 11px; line-height: 1.6; color: var(--text-tertiary); }

.whatif-empty-tip { margin: 4px 0 0; font-size: 12.5px; color: var(--text-tertiary); }

.whatif-placeholder { display: flex; flex-direction: column; align-items: flex-start; gap: 8px; color: var(--text-tertiary); }

.whatif-placeholder p { margin: 0; font-size: 12.5px; line-height: 1.7; }

.whatif-placeholder-sub { font-size: 11.5px; opacity: .85; }

@media (max-width: 960px) {
.prediction-grid { grid-template-columns: 1fr; gap: 18px; }

.whatif-panel { border-left: none; padding-left: 0; border-top: 1px solid var(--border-hairline); padding-top: 16px; }
}


/* 预测卡 · 夜色适配（这段样式来自功能版浅色稿，在深色看板上要整块转暗） */
.prediction-card {
  background: transparent;
  border-top: 1px solid rgba(243, 239, 230, 0.14);
  padding: 22px 0 4px;
}

.prediction-card .box-title {
  color: #f3efe6;
}

.prediction-card .box-sub {
  color: rgba(243, 239, 230, 0.5);
}

.calib-chip {
  background: #f3efe6;
  border: none;
  border-radius: 999px;
  padding: 6px 13px;
}

.calib-label {
  color: rgba(23, 24, 26, 0.55);
}

.calib-ece {
  color: #17181a;
}

.calib-samples {
  color: rgba(23, 24, 26, 0.45);
}

.prediction-list li {
  background: rgba(243, 239, 230, 0.04);
  border: 1px solid rgba(243, 239, 230, 0.09);
  border-radius: 10px;
  padding: 12px 14px;
}

.prediction-list li:hover {
  background: rgba(243, 239, 230, 0.08);
}

.prediction-list li.active {
  background: rgba(232, 67, 59, 0.12);
  border-color: rgba(232, 67, 59, 0.45);
}

.pred-name {
  color: #f3efe6;
}

.pred-level {
  color: rgba(243, 239, 230, 0.5);
}

.interval-track {
  background: rgba(243, 239, 230, 0.14);
}

.interval-range {
  background: rgba(232, 67, 59, 0.6);
}

.interval-dot {
  background: #f3efe6;
}

.pred-meta {
  color: rgba(243, 239, 230, 0.52);
}

.whatif-panel {
  border-left-color: rgba(243, 239, 230, 0.12);
}

.whatif-title {
  color: #f3efe6;
}

.whatif-gain,
.whatif-contrib {
  color: #6ee7b7;
}

.whatif-now,
.whatif-arrow {
  color: rgba(243, 239, 230, 0.45);
}

.whatif-after {
  color: #f3efe6;
}

.whatif-note,
.whatif-assumption,
.whatif-empty-tip,
.whatif-placeholder,
.whatif-placeholder-sub {
  color: rgba(243, 239, 230, 0.5);
}

.prediction-card :deep(.el-table) {
  --el-table-bg-color: transparent;
  --el-table-tr-bg-color: transparent;
  --el-table-header-bg-color: transparent;
  --el-table-text-color: rgba(243, 239, 230, 0.88);
  --el-table-header-text-color: rgba(243, 239, 230, 0.48);
  --el-table-border-color: rgba(243, 239, 230, 0.1);
  --el-table-row-hover-bg-color: rgba(243, 239, 230, 0.05);
  background: transparent;
}

.prediction-card :deep(.el-table__inner-wrapper::before) {
  display: none;
}


.slide--empty {
  padding: 40px 26px;
  color: rgba(243, 239, 230, 0.5);
  align-content: center;
}

.slide--empty p {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.8;
  max-width: 34em;
}

.slide--pred {
  padding: 20px 26px 18px;
  overflow-y: auto;
  align-content: start;
}

.slide--pred .prediction-card {
  border-top: none;
  padding: 0;
}

.slide--pred .box-title {
  font-size: 15px;
}

.slide--pred .box-sub {
  font-size: 11px;
  margin-top: 5px;
}

.slide--pred .prediction-grid {
  gap: 22px;
  margin-top: 12px;
}

.slide--pred .prediction-list li {
  padding: 9px 12px;
}

.slide--pred .pred-meta {
  font-size: 10.5px;
}

</style>