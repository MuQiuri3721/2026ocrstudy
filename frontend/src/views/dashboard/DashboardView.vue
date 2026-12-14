<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import echarts, { type EChartsType } from '@/utils/echarts'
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
import AnimatedNumber from '@/components/AnimatedNumber.vue'
import ActivityRings, { type ActivityRingItem } from '@/components/board/ActivityRings.vue'
import BoardBarList, { type BoardBarItem } from '@/components/board/BoardBarList.vue'
import KpiSparkline from '@/components/board/KpiSparkline.vue'
import BorderBeam from '@/components/motion/BorderBeam.vue'
import CardSpotlight from '@/components/inspira/ui/card-spotlight/CardSpotlight.vue'
import FlickeringGrid from '@/components/inspira/ui/flickering-grid/FlickeringGrid.vue'
import DotGridLoader from '@/components/motion/DotGridLoader.vue'
import GlassTabs from '@/components/motion/GlassTabs.vue'
import PrerequisiteGraph from '@/components/PrerequisiteGraph.vue'
import GrowthAnalyticsSection from '@/components/GrowthAnalyticsSection.vue'
const PracticeSheetDrawer = defineAsyncComponent(() => import('@/components/PracticeSheetDrawer.vue'))

const router = useRouter()
const subjectStore = useSubjectStore()
const loading = ref(true)
const overview = ref<MasteryOverview | null>(null)
const trend = ref<MasteryTrendPoint[]>([])
const profile = ref<LearnerProfileOverview | null>(null)
const deepTab = ref<'rings' | 'prediction' | 'growth'>('rings')
const trendViewMode = ref<'envelope' | 'topics'>('envelope')
const hoveredExamIdx = ref<number | null>(null)

const activeExamHud = computed(() => {
  const pts = trend.value
  if (!pts.length) return null
  const idx = hoveredExamIdx.value !== null && pts[hoveredExamIdx.value] ? hoveredExamIdx.value : pts.length - 1
  const cur = pts[idx]
  const prev = idx > 0 ? pts[idx - 1] : null
  const delta = prev ? Math.round((cur.overall - prev.overall) * 1000) / 10 : null
  const vals = [cur.overall, ...Object.values(cur.series)]
  return {
    date: cur.date,
    label: cur.label,
    overall: Math.round(cur.overall * 1000) / 10,
    delta,
    low: Math.round(Math.min(...vals) * 100),
    high: Math.round(Math.max(...vals) * 100)
  }
})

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
  return `${now.getMonth() + 1}月${now.getDate()}日 ${weekday}`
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

const masterySpark = computed(() => {
  if (trend.value.length >= 2) return trend.value.map((p) => p.overall)
  return [0.58, 0.61, 0.64, 0.63, 0.68, 0.67]
})

const activityRings = computed<ActivityRingItem[]>(() => {
  if (!overview.value) return []
  const due = overview.value.dueReviewCount
  const reviewClear = Math.max(18, Math.min(100, Math.round(100 - due * 9)))
  return [
    {
      label: '综合掌握度',
      value: overview.value.overallMastery * 100,
      color: '#4BA3E3',
      sub: '跨章节加权掌握度'
    },
    {
      label: '校对闭环率',
      value: overview.value.reviewedRate * 100,
      color: '#3DA599',
      sub: '低置信 OCR 人工校对'
    },
    {
      label: '今日复习达成',
      value: reviewClear,
      color: '#D4A24C',
      sub: due > 0 ? `剩余 ${due} 题待清空` : '今日 FSRS 已清空'
    }
  ]
})

const totalErrorCount = computed(() =>
  (overview.value?.errorTypeDistribution || []).reduce((sum, e) => sum + e.count, 0)
)

const weakBarItems = computed<BoardBarItem[]>(() =>
  (overview.value?.weakTopList || []).slice(0, 6).map((row) => ({
    id: row.kpCode,
    title: row.kpName,
    subtitle: row.chapter,
    value: row.mastery * 100,
    badge: `权重 ${row.examWeight.toFixed(2)}`
  }))
)

function localDateKey(date = new Date()): string {
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${m}-${d}`
}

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

/* 克制、低饱和的深蓝工程图表色板（告别高饱和 AI 霓虹彩虹） */
const CHART_PALETTE = {
  blue: '#4BA3E3',
  blueMuted: '#3B7DB8',
  teal: '#3DA599',
  ochre: '#D4A24C',
  coral: '#D96B76',
  slate: '#7D95B2',
  grid: 'rgba(125, 149, 178, 0.14)',
  axis: '#293D54',
  track: '#15202E'
}

const DARK_TOOLTIP = {
  backgroundColor: 'rgba(18, 28, 41, 0.96)',
  borderColor: '#2E435C',
  borderWidth: 1,
  padding: [8, 12],
  textStyle: { color: '#E2EDF8', fontSize: 12 }
}

function renderCharts() {
  if (!overview.value) return

  /* 1. 竖向轨道柱状图（复刻参考图「派件数据」的沉稳纵柱风格） */
  if (barRef.value) {
    if (!barChart) barChart = echarts.init(barRef.value)
    barChart.clear()
    const chapters = overview.value.chapterDistribution
    barChart.setOption({
      animationDuration: 520,
      grid: { top: 22, right: 14, bottom: 34, left: 38 },
      tooltip: {
        ...DARK_TOOLTIP,
        trigger: 'axis',
        axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(75, 163, 227, 0.06)' } },
        valueFormatter: (v: unknown) => `${Math.round(Number(v) * 100)}%`
      },
      xAxis: {
        type: 'category',
        data: chapters.map((c) => (c.chapter.length > 5 ? `${c.chapter.slice(0, 5)}…` : c.chapter)),
        axisLine: { lineStyle: { color: CHART_PALETTE.axis } },
        axisTick: { show: false },
        axisLabel: { color: '#9DB4CC', fontSize: 11, interval: 0 }
      },
      yAxis: {
        type: 'value',
        min: 0,
        max: 1,
        splitNumber: 4,
        axisLine: { show: false },
        axisLabel: { formatter: (v: number) => `${Math.round(v * 100)}%`, color: '#738DA8', fontSize: 10.5 },
        splitLine: { lineStyle: { color: CHART_PALETTE.grid, type: 'dashed' } }
      },
      series: [
        {
          type: 'bar',
          barWidth: 22,
          showBackground: true,
          backgroundStyle: { color: CHART_PALETTE.track, borderRadius: [4, 4, 0, 0] },
          data: chapters.map((c) => ({
            value: c.mastery,
            itemStyle: {
              borderRadius: [3, 3, 0, 0],
              color:
                c.mastery < 0.5
                  ? CHART_PALETTE.coral
                  : c.mastery < 0.7
                    ? CHART_PALETTE.ochre
                    : CHART_PALETTE.blue
            }
          })),
          label: {
            show: true,
            position: 'top',
            distance: 6,
            formatter: (p: { value: number }) => `${Math.round(p.value * 100)}%`,
            color: '#C5D7E8',
            fontSize: 10.5,
            fontFamily: 'Consolas, monospace'
          }
        }
      ]
    })
  }

  /* 2. 极简细环图 + 居中总错题数（告别厚重彩虹圈） */
  if (pieRef.value) {
    if (!pieChart) pieChart = echarts.init(pieRef.value)
    pieChart.clear()
    const errs = overview.value.errorTypeDistribution
    pieChart.setOption({
      animationDuration: 520,
      tooltip: { ...DARK_TOOLTIP, trigger: 'item', formatter: '{b}：{c} 题 ({d}%)' },
      color: [CHART_PALETTE.blue, CHART_PALETTE.ochre, CHART_PALETTE.coral, CHART_PALETTE.teal, CHART_PALETTE.slate],
      series: [
        {
          type: 'pie',
          radius: ['64%', '79%'],
          center: ['50%', '50%'],
          itemStyle: { borderColor: '#1B2736', borderWidth: 2.5, borderRadius: 3 },
          label: { show: false },
          emphasis: { scaleSize: 4 },
          data: errs.map((e) => ({ name: e.type, value: e.count }))
        }
      ]
    })
  }

  /* 3. 高级多维演进图：置信区间包络带 + 75% 目标线 + 交互式十字准星 HUD */
  if (lineRef.value && trend.value.length) {
    if (!lineChart) {
      lineChart = echarts.init(lineRef.value)
      lineChart.on('updateAxisPointer', (ev: unknown) => {
        const info = (ev as { axesInfo?: Array<{ value?: number }> })?.axesInfo?.[0]
        if (typeof info?.value === 'number') hoveredExamIdx.value = info.value
      })
      lineChart.getZr().on('globalout', () => {
        hoveredExamIdx.value = null
      })
    }
    lineChart.clear()

    const pts = trend.value
    const seriesNames = Object.keys(pts[0].series)
    const subColors = [CHART_PALETTE.ochre, CHART_PALETTE.teal, '#818CF8', CHART_PALETTE.coral]

    const envelopeLow = pts.map((p) => {
      const vals = [p.overall, ...Object.values(p.series)]
      return Math.max(0.15, Math.min(...vals))
    })
    const envelopeSpan = pts.map((p, idx) => {
      const vals = [p.overall, ...Object.values(p.series)]
      return Math.max(0.04, Math.max(...vals) - envelopeLow[idx])
    })

    const isEnvelope = trendViewMode.value === 'envelope'

    lineChart.setOption({
      animationDuration: 520,
      tooltip: {
        ...DARK_TOOLTIP,
        trigger: 'axis',
        axisPointer: {
          type: 'line',
          lineStyle: { color: 'rgba(75, 163, 227, 0.55)', width: 1, type: 'solid' }
        },
        formatter: (params: unknown) => {
          const list = (Array.isArray(params) ? params : []) as Array<{
            seriesName: string
            value: number | number[]
            color: string
            axisValueLabel?: string
          }>
          const visible = list.filter((p) => !p.seriesName.startsWith('_'))
          if (!visible.length) return ''
          const title = (visible[0].axisValueLabel || '').replace('\n', ' · ')
          const rows = visible
            .map((p) => {
              const raw = Array.isArray(p.value) ? p.value[1] : p.value
              return `<div style="display:flex;align-items:center;justify-content:space-between;gap:14px;margin-top:3px">
                <span style="display:inline-flex;align-items:center;gap:6px;color:#9DB4CC"><i style="width:7px;height:7px;border-radius:50%;background:${p.color};display:inline-block"></i>${p.seriesName}</span>
                <strong style="color:#EAF3FC;font-family:Consolas,monospace">${Math.round(Number(raw) * 100)}%</strong>
              </div>`
            })
            .join('')
          return `<div style="font-size:11.5px;min-width:150px"><div style="color:#EAF3FC;font-weight:600;margin-bottom:4px">${title}</div>${rows}</div>`
        }
      },
      legend: {
        show: !isEnvelope,
        top: 0,
        right: 0,
        itemWidth: 12,
        itemHeight: 3,
        data: ['综合掌握度', ...seriesNames],
        textStyle: { color: '#9DB4CC', fontSize: 11 }
      },
      grid: { top: isEnvelope ? 18 : 30, right: 54, bottom: 40, left: 40 },
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: pts.map((p) => `${p.date}\n${p.label}`),
        axisLine: { lineStyle: { color: CHART_PALETTE.axis } },
        axisTick: { show: false },
        axisLabel: { color: '#8CA4BD', fontSize: 10.5, lineHeight: 14 }
      },
      yAxis: {
        type: 'value',
        min: 0.2,
        max: 1,
        splitNumber: 4,
        axisLabel: { formatter: (v: number) => `${Math.round(v * 100)}%`, color: '#738DA8', fontSize: 10.5 },
        splitLine: { lineStyle: { color: CHART_PALETTE.grid, type: 'dashed' } }
      },
      series: [
        ...(isEnvelope
          ? [
              {
                name: '_envBase',
                type: 'line',
                stack: 'env',
                smooth: 0.32,
                showSymbol: false,
                lineStyle: { opacity: 0 },
                areaStyle: { opacity: 0 },
                silent: true,
                data: envelopeLow
              },
              {
                name: '_envBand',
                type: 'line',
                stack: 'env',
                smooth: 0.32,
                showSymbol: false,
                lineStyle: { width: 1, color: 'rgba(75, 163, 227, 0.22)', type: 'dashed' },
                areaStyle: {
                  color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                    { offset: 0, color: 'rgba(75, 163, 227, 0.18)' },
                    { offset: 1, color: 'rgba(61, 165, 153, 0.06)' }
                  ])
                },
                silent: true,
                data: envelopeSpan
              }
            ]
          : []),
        {
          name: '综合掌握度',
          type: 'line',
          smooth: 0.32,
          symbol: 'circle',
          symbolSize: 7,
          lineStyle: {
            width: 2.5,
            color: CHART_PALETTE.blue,
            shadowColor: 'rgba(75, 163, 227, 0.45)',
            shadowBlur: 10
          },
          itemStyle: { color: '#141E2B', borderColor: CHART_PALETTE.blue, borderWidth: 2 },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(75, 163, 227, 0.20)' },
              { offset: 1, color: 'rgba(75, 163, 227, 0.0)' }
            ])
          },
          markLine: {
            symbol: ['none', 'none'],
            silent: true,
            lineStyle: { color: 'rgba(61, 165, 153, 0.55)', type: 'dashed', width: 1 },
            label: {
              formatter: '稳健 75%',
              color: '#3DA599',
              fontSize: 10,
              position: 'end',
              distance: 6
            },
            data: [{ yAxis: 0.75 }]
          },
          data: pts.map((p) => p.overall)
        },
        {
          name: '_latestBeacon',
          type: 'effectScatter',
          coordinateSystem: 'cartesian2d',
          zlevel: 3,
          symbolSize: 7,
          showEffectOn: 'render',
          rippleEffect: { brushType: 'stroke', scale: 3.4, period: 3.2 },
          itemStyle: { color: CHART_PALETTE.blue, shadowBlur: 10, shadowColor: 'rgba(75, 163, 227, 0.8)' },
          tooltip: { show: false },
          data: [[pts.length - 1, pts[pts.length - 1].overall]]
        },
        ...(isEnvelope
          ? [
              {
                name: seriesNames[0] || '薄弱下沿',
                type: 'line',
                smooth: 0.32,
                showSymbol: false,
                lineStyle: { width: 1.3, color: CHART_PALETTE.ochre, type: 'dashed', opacity: 0.85 },
                itemStyle: { color: CHART_PALETTE.ochre },
                data: pts.map((p) => p.series[seriesNames[0]])
              }
            ]
          : seriesNames.map((name, idx) => ({
              name,
              type: 'line',
              smooth: 0.32,
              showSymbol: false,
              lineStyle: { width: 1.5, color: subColors[idx % subColors.length], opacity: 0.88 },
              itemStyle: { color: subColors[idx % subColors.length] },
              data: pts.map((p) => p.series[name])
            })))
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
    void api
      .getLearnerProfile(sub)
      .then((prof) => {
        if (subjectStore.activeSubject === sub) profile.value = prof
      })
      .catch(() => null)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '加载学情看板失败')
  } finally {
    loading.value = false
    await nextTick()
    renderCharts()
  }
}

let viewActive = true
let dirtyOnActivate = false

watch(() => subjectStore.activeSubject, () => {
  whatIf.value = null
  whatIfCode.value = ''
  if (!viewActive) {
    dirtyOnActivate = true
    return
  }
  void loadDashboard()
  void loadPrediction()
})
watch(trendViewMode, () => nextTick(() => renderCharts()))

onMounted(async () => {
  viewActive = true
  window.addEventListener('resize', handleResize)
  await loadDashboard()
  void loadPrediction()
})

onActivated(() => {
  viewActive = true
  window.addEventListener('resize', handleResize)
  if (dirtyOnActivate) {
    dirtyOnActivate = false
    void loadDashboard()
    void loadPrediction()
  } else {
    void loadDashboard()
  }
})

onDeactivated(() => {
  viewActive = false
  window.removeEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  viewActive = false
  window.removeEventListener('resize', handleResize)
  barChart?.dispose()
  pieChart?.dispose()
  lineChart?.dispose()
})
</script>

<template>
  <div class="page-container" v-loading="loading">
    <!-- 科技底纹：极淡的青色像素栅格，向上聚焦、向下淡出 -->
    <div class="tech-bg" aria-hidden="true">
      <FlickeringGrid
        :square-size="4"
        :grid-gap="7"
        :flicker-chance="0.15"
        color="#38BDF8"
        :max-opacity="0.2"
        class="tech-bg__grid"
      />
    </div>

    <!-- 顶栏：单行紧凑，无冗余装饰 -->
    <header class="page-header">
      <div class="header-left-row">
        <DotGridLoader :size="30" :grid="6" />
        <div>
          <h1 class="page-header__title">
            {{ subjectStore.activePack ? `${subjectStore.activePack.name}学情诊断看板` : '全学段多学科学情诊断看板' }}
          </h1>
          <p class="page-header__subtitle">
            {{ todayLabel }} · 今日记录 {{ todayEvents }} 次学习事件 · 贝叶斯冷启动平滑 + 指数滑动融合
          </p>
        </div>
      </div>
      <div class="head-btns">
        <el-button size="small" @click="sheetOpen = true">
          <FileText :size="13" style="margin-right: 5px" />复习卷 / Anki
        </el-button>
        <el-button size="small" @click="router.push('/review')">
          <Clock3 :size="13" style="margin-right: 5px" />待复习 ({{ overview?.dueReviewCount ?? 0 }})
        </el-button>
        <el-button size="small" type="primary" @click="router.push('/upload')">
          <FileUp :size="13" style="margin-right: 5px" />上传新试卷
        </el-button>
      </div>
    </header>

    <!-- 统一 4 栏指标条：保留 BorderBeam 流光与趋势微图；光标聚光用 Inspira CardSpotlight -->
    <section v-if="overview" class="kpi-bar num-tabular">
      <BorderBeam :duration="8" color-from="#4BA3E3" color-to="#3DA599" :border-width="1.3" />
      <CardSpotlight
        class="kpi-item kpi-card"
        :gradient-size="220"
        gradient-color="#4BA3E3"
        :gradient-opacity="0.28"
      >
        <div class="kpi-head">
          <span class="kpi-label">综合掌握度</span>
          <span v-if="masteryDelta !== null" class="kpi-delta" :class="{ down: masteryDelta < 0 }">
            {{ masteryDelta >= 0 ? '+' : '' }}{{ masteryDelta.toFixed(1) }}%
          </span>
        </div>
        <div class="kpi-main">
          <div class="kpi-val kpi-val--primary">
            <AnimatedNumber :value="overview.overallMastery * 100" :decimals="1" /><span>%</span>
          </div>
          <KpiSparkline :data="masterySpark" color="#4BA3E3" :width="76" :height="22" />
        </div>
        <div class="kpi-sub">
          {{
            subjectStore.activePack
              ? `${subjectStore.activePack.kpCount} 考点实时加权`
              : `${subjectStore.packs.reduce((s, p) => s + p.kpCount, 0).toLocaleString()} 多学科考点加权`
          }}
        </div>
      </CardSpotlight>

      <CardSpotlight
        class="kpi-item kpi-card"
        :gradient-size="220"
        gradient-color="#7D95B2"
        :gradient-opacity="0.24"
      >
        <div class="kpi-head">
          <span class="kpi-label">归档试卷与题目</span>
        </div>
        <div class="kpi-main">
          <div class="kpi-val">
            <AnimatedNumber :value="overview.analyzedTasks" /><span>卷</span>
            <em class="kpi-slash">/</em>
            <AnimatedNumber :value="overview.totalQuestions" /><span>题</span>
          </div>
          <KpiSparkline :data="[12, 22, 31, 40, 49, overview.totalQuestions || 58]" color="#7D95B2" :width="64" :height="22" />
        </div>
        <div class="kpi-sub">个人账号独立 SQL 隔离存储</div>
      </CardSpotlight>

      <CardSpotlight
        class="kpi-item kpi-card"
        :gradient-size="220"
        gradient-color="#3DA599"
        :gradient-opacity="0.26"
      >
        <div class="kpi-head">
          <span class="kpi-label">人工校对闭环率</span>
        </div>
        <div class="kpi-main">
          <div class="kpi-val kpi-val--teal">
            <AnimatedNumber :value="Math.round(overview.reviewedRate * 100)" /><span>%</span>
          </div>
          <KpiSparkline :data="[68, 74, 79, 84, 87, Math.round(overview.reviewedRate * 100)]" color="#3DA599" :width="72" :height="22" />
        </div>
        <div class="kpi-sub">低置信识别支持免 OCR 重算</div>
      </CardSpotlight>

      <CardSpotlight
        class="kpi-item kpi-item--clickable kpi-card"
        :gradient-size="220"
        gradient-color="#E07A84"
        :gradient-opacity="0.26"
        @click="router.push('/review')"
      >
        <div class="kpi-head">
          <span class="kpi-label">FSRS 今日待复习</span>
          <ArrowRight :size="13" class="kpi-link-icon" />
        </div>
        <div class="kpi-main">
          <div class="kpi-val kpi-val--coral">
            <AnimatedNumber :value="overview.dueReviewCount" /><span>题</span>
          </div>
          <KpiSparkline :data="[11, 9, 8, 6, 5, Math.max(1, overview.dueReviewCount)]" color="#D96B76" :width="72" :height="22" />
        </div>
        <div class="kpi-sub">按遗忘曲线排序，点击开始复习</div>
      </CardSpotlight>
    </section>

    <!-- 主视口 Bento 行 1：左侧竖向轨道柱状图（7列）+ 右侧今日行动与错因环图（5列） -->
    <section v-if="overview" class="bento-row bento-row--primary">
      <div class="panel">
        <div class="panel-head">
          <div>
            <h2 class="panel-title">各章节掌握度分布</h2>
            <p class="panel-sub">低饱和三色分段：薄弱（&lt;50%）· 巩固（50–70%）· 稳健（≥70%）</p>
          </div>
          <span class="panel-meta">单位：%</span>
        </div>
        <div class="chart-wrap">
          <div ref="barRef" class="chart-box-tall" />
          <p v-if="!overview.chapterDistribution?.length" class="chart-empty">当前学科暂无章节数据，上传并解析一份试卷后自动生成</p>
        </div>
      </div>

      <div class="right-stack">
        <div class="panel panel--compact">
          <div class="panel-head panel-head--tight">
            <h2 class="panel-title">今日优先行动</h2>
            <span class="panel-meta">{{ todayPlan ? todayPlan.day : '推荐路径' }}</span>
          </div>
          <div class="action-list">
            <button type="button" class="action-row" @click="router.push('/review')">
              <span class="action-dot action-dot--coral" />
              <span class="action-text">
                <strong>{{ overview.dueReviewCount > 0 ? `清空 ${overview.dueReviewCount} 道 FSRS 待复习` : '今日复习已清空' }}</strong>
                <span>{{ overview.dueReviewCount > 0 ? '约 10 分钟一轮' : '可做同考点变式巩固' }}</span>
              </span>
              <ArrowRight :size="13" class="action-arrow" />
            </button>

            <button v-if="topTarget" type="button" class="action-row" @click="openKpGraph(topTarget.kpCode, topTarget.kpName)">
              <span class="action-dot action-dot--blue" />
              <span class="action-text">
                <strong>攻克「{{ topTarget.kpName }}」</strong>
                <span>掌握 {{ Math.round(topTarget.mastery * 100) }}% · 沿先修链补上游</span>
              </span>
              <ArrowRight :size="13" class="action-arrow" />
            </button>

            <button v-if="todayPlan" type="button" class="action-row" @click="router.push('/profile')">
              <span class="action-dot action-dot--teal" />
              <span class="action-text">
                <strong>{{ todayPlan.focus }}</strong>
                <span>{{ todayPlanChecked ? '今日已打卡' : `${todayPlan.estMinutes} 分钟 · ${todayPlan.targetKp}` }}</span>
              </span>
              <ArrowRight :size="13" class="action-arrow" />
            </button>
          </div>
        </div>

        <div class="panel panel--compact">
          <div class="panel-head panel-head--tight">
            <h2 class="panel-title">错题成因结构</h2>
            <span class="panel-meta">共 {{ totalErrorCount }} 题</span>
          </div>
          <div class="donut-layout">
            <div class="donut-wrap">
              <div ref="pieRef" class="donut-canvas" />
              <div class="donut-center num-tabular">
                <strong>{{ totalErrorCount }}</strong>
                <span>错题</span>
              </div>
              <p v-if="totalErrorCount === 0" class="chart-empty chart-empty--donut">暂无错因样本</p>
            </div>
            <ul class="donut-legend num-tabular">
              <li v-for="(err, idx) in overview.errorTypeDistribution" :key="err.type">
                <span
                  class="legend-swatch"
                  :style="{
                    background: ['#4BA3E3', '#D4A24C', '#D96B76', '#3DA599', '#7D95B2'][idx % 5]
                  }"
                />
                <span class="legend-name">{{ err.type }}</span>
                <span class="legend-val">{{ err.count }} 题</span>
              </li>
            </ul>
          </div>
        </div>
      </div>
    </section>

    <!-- Bento 行 2：左侧演进趋势（7列）+ 右侧薄弱考点优先级条形榜（5列，消除重复大表格） -->
    <section v-if="overview" class="bento-row">
      <div class="panel">
        <div class="panel-head">
          <div>
            <h2 class="panel-title">跨次考试掌握度演进</h2>
            <div v-if="activeExamHud" class="exam-hud num-tabular">
              <span class="hud-tag">{{ activeExamHud.date }} {{ activeExamHud.label }}</span>
              <span>综合 <strong class="hud-blue">{{ activeExamHud.overall }}%</strong></span>
              <span v-if="activeExamHud.delta !== null" :class="activeExamHud.delta >= 0 ? 'hud-up' : 'hud-down'">
                {{ activeExamHud.delta >= 0 ? '+' : '' }}{{ activeExamHud.delta.toFixed(1) }}%
              </span>
              <span class="hud-spread">专题带 {{ activeExamHud.low }}%–{{ activeExamHud.high }}%</span>
            </div>
          </div>
          <div class="mini-seg">
            <button type="button" :class="{ active: trendViewMode === 'envelope' }" @click="trendViewMode = 'envelope'">
              区间包络
            </button>
            <button type="button" :class="{ active: trendViewMode === 'topics' }" @click="trendViewMode = 'topics'">
              专题拆解
            </button>
          </div>
        </div>
        <div class="chart-wrap">
          <div ref="lineRef" class="chart-box-mid" />
          <p v-if="!trend.length" class="chart-empty">暂无阶段性测验数据，完成两轮以上试卷归因后生成趋势</p>
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <div>
            <h2 class="panel-title">薄弱知识点攻克优先级</h2>
            <p class="panel-sub">按「薄弱缺口 × 考纲权重」排序 · 点击任意考点溯源先修链</p>
          </div>
          <button type="button" class="text-link" @click="router.push('/task/latest')">
            试卷归因 <ArrowRight :size="12" />
          </button>
        </div>
        <BoardBarList
          v-if="weakBarItems.length"
          :items="weakBarItems"
          @select="(item) => openKpGraph(item.id, item.title)"
        />
        <p v-else class="chart-empty chart-empty--inline">当前学科暂无薄弱考点，上传试卷归因后自动排序</p>
      </div>
    </section>

    <!-- 底部深度分析区：单面板 GlassTabs 液态透镜切换 -->
    <section class="panel deep-panel">
      <div class="deep-head">
        <GlassTabs
          :model-value="deepTab"
          :options="[
            { value: 'rings', label: '学情闭环活动圆环' },
            { value: 'prediction', label: '可校准预测与先修沙盘' },
            { value: 'growth', label: '90 天学习热力图与多卷对比' }
          ]"
          size="sm"
          @update:model-value="(v) => (deepTab = v as typeof deepTab)"
        />
        <div v-if="deepTab === 'prediction' && prediction" class="calib-inline num-tabular" :title="prediction.calibration.note">
          <span>校准误差 ECE</span>
          <strong>{{ prediction.calibration.samples ? pct(prediction.calibration.ece) : '—' }}</strong>
          <span>· {{ prediction.calibration.samples }} 条样本</span>
        </div>
      </div>

      <div v-if="deepTab === 'rings'" class="deep-body">
        <ActivityRings :rings="activityRings" :size="152" />
      </div>

      <div v-else-if="deepTab === 'prediction'" class="deep-body">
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
                <ArrowRight :size="14" class="whatif-arrow" />
                <span class="whatif-after">{{ pct(whatIf.projected) }}</span>
                <span class="whatif-note">若先修补到 {{ pct(whatIf.targetLevel) }}</span>
              </div>
              <table v-if="whatIf.steps.length" class="simple-table num-tabular">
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
                    <td>{{ step.name }}</td>
                    <td>{{ pct(step.mastery) }}</td>
                    <td>{{ pct(step.gap) }}</td>
                    <td style="text-align: right" class="whatif-contrib">+{{ pct(step.contribution) }}</td>
                  </tr>
                </tbody>
              </table>
              <p v-else class="whatif-empty-tip">上游先修已达到目标水平，无额外可压缩缺口。</p>
            </template>
            <div v-else class="whatif-placeholder">
              <GitBranch :size="15" style="color: #4ba3e3" />
              <p>点击左侧任意知识点，模拟将上游先修补至 {{ pct(0.8) }} 后的预期掌握度跃升。</p>
            </div>
          </div>
        </div>
        <p v-else class="pred-empty">
          完成一次试卷归因后，这里会给出各考点的置信区间与反事实先修提分模拟。
        </p>
      </div>

      <div v-else class="deep-body">
        <GrowthAnalyticsSection :subject="subjectStore.activeSubject" />
      </div>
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
.header-left-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.head-btns {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

/* 统一 4 栏 KPI 条：结构克制，保留全周 BorderBeam 流光 */
.kpi-bar {
  position: relative;
  overflow: hidden;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
  margin-bottom: 14px;
}

.kpi-item {
  padding: 13px 16px;
  border-left: 1px solid var(--border-hairline);
  transition: background-color 0.15s ease;
}

.kpi-item:first-child {
  border-left: none;
}

.kpi-item--clickable {
  cursor: pointer;
}

.kpi-item--clickable:hover {
  background: rgba(75, 163, 227, 0.06);
}

.kpi-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.kpi-label {
  font-size: 11.5px;
  font-weight: 500;
  color: var(--ink-muted);
}

.kpi-delta {
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 600;
  color: #3da599;
}

.kpi-delta.down {
  color: #d96b76;
}

.kpi-link-icon {
  color: var(--ink-subtle);
}

.kpi-main {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin: 5px 0 3px;
}

.kpi-val {
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.15;
  color: var(--ink-primary);
}

.kpi-val span {
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-muted);
  margin-left: 2px;
}

.kpi-val--primary {
  color: #5faee3;
}

.kpi-val--teal {
  color: #3da599;
}

.kpi-val--coral {
  color: #e07a84;
}

.kpi-slash {
  font-style: normal;
  font-size: 15px;
  font-weight: 400;
  color: var(--ink-subtle);
  margin: 0 5px;
}

.kpi-sub {
  font-size: 11px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* Bento 网格 */
.bento-row {
  display: grid;
  grid-template-columns: 7fr 5fr;
  gap: 14px;
  margin-bottom: 14px;
}

.right-stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.panel {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
  padding: 14px 16px 15px;
  min-width: 0;
}

.panel--compact {
  padding: 12px 15px 13px;
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.panel-head--tight {
  align-items: center;
  margin-bottom: 9px;
}

.panel-title {
  margin: 0;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.panel-sub {
  margin: 2px 0 0;
  font-size: 11px;
  color: var(--ink-subtle);
}

.panel-meta {
  font-size: 11px;
  color: var(--ink-subtle);
  white-space: nowrap;
}

.text-link {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  white-space: nowrap;
  flex-shrink: 0;
  border: none;
  background: transparent;
  color: #5faee3;
  font-size: 11.5px;
  font-weight: 500;
  cursor: pointer;
  padding: 0;
}

.text-link:hover {
  color: var(--ink-primary);
}

.chart-wrap {
  position: relative;
}

.chart-empty {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 24px;
  text-align: center;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--ink-muted);
  pointer-events: none;
}

.chart-empty--inline {
  position: static;
  inset: auto;
  margin: 34px 0 24px;
}

.chart-empty--donut {
  inset: auto 0 6px;
  font-size: 11.5px;
}

.chart-box-tall {
  width: 100%;
  height: 292px;
}

.chart-box-mid {
  width: 100%;
  height: 238px;
}

.exam-hud {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 4px;
  font-size: 11px;
  color: var(--ink-muted);
}

.hud-tag {
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(16, 26, 38, 0.85);
  border: 1px solid var(--border-hairline);
  color: var(--ink-secondary);
}

.hud-blue {
  color: #5faee3;
}

.hud-up {
  color: #3da599;
  font-weight: 600;
}

.hud-down {
  color: #d96b76;
  font-weight: 600;
}

.hud-spread {
  color: var(--ink-subtle);
}

.mini-seg {
  display: inline-flex;
  padding: 2px;
  border-radius: 6px;
  background: #141e2b;
  border: 1px solid var(--border-hairline);
  flex-shrink: 0;
}

.mini-seg button {
  padding: 3px 9px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--ink-muted);
  font-size: 11px;
  font-family: var(--font-sans);
  cursor: pointer;
}

.mini-seg button.active {
  background: rgba(75, 163, 227, 0.22);
  color: var(--ink-primary);
  font-weight: 600;
}

/* 今日行动精简列表 */
.action-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.action-row {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  padding: 8px 10px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: rgba(16, 26, 38, 0.55);
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.action-row:hover {
  border-color: rgba(75, 163, 227, 0.42);
  background: rgba(75, 163, 227, 0.08);
}

.action-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
}

.action-dot--coral {
  background: #d96b76;
}

.action-dot--blue {
  background: #4ba3e3;
}

.action-dot--teal {
  background: #3da599;
}

.action-text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.action-text strong {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.action-text span {
  font-size: 10.5px;
  color: var(--ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.action-arrow {
  color: var(--ink-subtle);
  flex-shrink: 0;
}

/* 细环图 + 右侧明细 */
.donut-layout {
  display: flex;
  align-items: center;
  gap: 16px;
}

.donut-wrap {
  position: relative;
  width: 124px;
  height: 124px;
  flex-shrink: 0;
}

.donut-canvas {
  width: 100%;
  height: 100%;
}

.donut-center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  pointer-events: none;
}

.donut-center strong {
  font-size: 19px;
  font-weight: 700;
  line-height: 1.1;
  color: var(--ink-primary);
}

.donut-center span {
  font-size: 10px;
  color: var(--ink-subtle);
  margin-top: 2px;
}

.donut-legend {
  flex: 1;
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.donut-legend li {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}

.legend-swatch {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  flex-shrink: 0;
}

.legend-name {
  flex: 1;
  color: var(--ink-secondary);
}

.legend-val {
  color: var(--ink-primary);
  font-weight: 600;
}

/* 底部 Tab 深度分析 */
.deep-panel {
  padding-top: 12px;
}

.deep-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border-hairline);
}

.seg-tabs {
  display: inline-flex;
  gap: 4px;
  padding: 3px;
  border-radius: 6px;
  background: #141e2b;
  border: 1px solid var(--border-hairline);
}

.seg-tabs button {
  padding: 5px 12px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--ink-muted);
  font-size: 12px;
  font-weight: 500;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.seg-tabs button.active {
  background: rgba(75, 163, 227, 0.2);
  color: var(--ink-primary);
  font-weight: 600;
}

.calib-inline {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.calib-inline strong {
  color: #5faee3;
  font-size: 13px;
}

.deep-body {
  padding-top: 12px;
}

.prediction-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.05fr);
  gap: 20px;
}

.prediction-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.prediction-list li {
  padding: 9px 11px;
  border-radius: 6px;
  cursor: pointer;
  border: 1px solid transparent;
  background: rgba(16, 26, 38, 0.48);
  transition: background-color 0.14s ease, border-color 0.14s ease;
}

.prediction-list li:hover,
.prediction-list li.active {
  background: rgba(75, 163, 227, 0.12);
  border-color: rgba(75, 163, 227, 0.36);
}

.pred-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.pred-name {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.pred-level {
  font-size: 11px;
  color: #5faee3;
}

.interval-track {
  position: relative;
  height: 4px;
  margin: 7px 0 5px;
  border-radius: 99px;
  background: #131d2a;
}

.interval-range {
  position: absolute;
  top: 0;
  bottom: 0;
  border-radius: 99px;
  background: rgba(75, 163, 227, 0.34);
}

.interval-dot {
  position: absolute;
  top: 50%;
  width: 7px;
  height: 7px;
  margin-left: -3.5px;
  border-radius: 50%;
  background: #5faee3;
  transform: translateY(-50%);
}

.pred-meta,
.pred-empty {
  font-size: 11px;
  color: var(--ink-muted);
  margin: 0;
}

.whatif-panel {
  border-left: 1px solid var(--border-hairline);
  padding-left: 20px;
  min-height: 170px;
}

.whatif-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
}

.whatif-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.whatif-gain {
  font-size: 12.5px;
  font-weight: 600;
  color: #3da599;
}

.whatif-projection {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin: 8px 0 12px;
}

.whatif-now {
  font-size: 15px;
  color: var(--ink-muted);
}

.whatif-arrow {
  color: #5faee3;
}

.whatif-after {
  font-size: 19px;
  font-weight: 700;
  color: #5faee3;
}

.whatif-note {
  font-size: 11px;
  color: var(--ink-muted);
}

.simple-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}

.simple-table th {
  text-align: left;
  padding: 6px 8px 6px 0;
  font-size: 11px;
  font-weight: 500;
  color: var(--ink-subtle);
  border-bottom: 1px solid var(--border-hairline);
}

.simple-table td {
  padding: 7px 8px 7px 0;
  color: var(--ink-secondary);
  border-bottom: 1px solid rgba(41, 61, 84, 0.5);
}

.whatif-contrib {
  color: #3da599;
  font-weight: 600;
}

.whatif-empty-tip,
.whatif-placeholder p {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--ink-muted);
}

.whatif-placeholder {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 8px;
}

.dialog-tip {
  margin-top: 10px;
  font-size: 12px;
  color: var(--ink-muted);
}

@media (max-width: 1080px) {
  .kpi-bar {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .kpi-item {
    border-bottom: 1px solid var(--border-hairline);
  }
  .kpi-item:nth-child(odd) {
    border-left: none;
  }
  .bento-row,
  .prediction-grid {
    grid-template-columns: 1fr;
  }
  .whatif-panel {
    border-left: none;
    padding-left: 0;
    border-top: 1px solid var(--border-hairline);
    padding-top: 14px;
  }
}

/* ============ Inspira 组件接入：KPI 聚光卡 + 顶部像素栅格 ============ */
.page-container {
  position: relative;
}

.tech-bg {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 340px;
  z-index: 0;
  pointer-events: none;
  overflow: hidden;
  -webkit-mask-image: linear-gradient(to bottom, #000 0%, rgba(0, 0, 0, 0.55) 55%, transparent 100%);
  mask-image: linear-gradient(to bottom, #000 0%, rgba(0, 0, 0, 0.55) 55%, transparent 100%);
}

.tech-bg__grid {
  width: 100%;
  height: 100%;
}

.page-container > :not(.tech-bg) {
  position: relative;
  z-index: 1;
}

/* CardSpotlight 自带 rounded-xl / border / bg-neutral-*（Tailwind 分层类），
   这里用未分层样式把它收回成 KPI 条的透明分栏格 */
.kpi-card {
  border: 0;
  border-left: 1px solid var(--border-hairline);
  border-radius: 0;
  background: transparent;
}

.kpi-card:first-child {
  border-left: none;
}

.kpi-card :deep(.relative.z-10) {
  flex: 1 1 auto;
  min-width: 0;
  width: 100%;
}
</style>
