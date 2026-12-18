<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import echarts, { type EChartsType } from '@/utils/echarts'
import { ArrowRight, Box, Clock3, FileText, FileUp, GitBranch, LayoutGrid, Share2, X } from 'lucide-vue-next'
import { api } from '@/api/client'
import LoadErrorState from '@/components/LoadErrorState.vue'
import { useLoadError } from '@/composables/useLoadError'
import { shareStudySummary, triggerHaptic } from '@/utils/deviceCapabilities'
import { formatDayLabel } from '@/utils/displayLabels'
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
import { releaseViewport, useViewport } from '@/composables/useViewport'
import { useMagnetic, useScramble, useTilt } from '@/composables/useMotion'
import AnimatedNumber from '@/components/AnimatedNumber.vue'
import ActivityRings, { type ActivityRingItem } from '@/components/board/ActivityRings.vue'
import BlueprintCore3D, { type BlueprintNode } from '@/components/board/BlueprintCore3D.vue'
import BlueprintStageDeck, { type StageSlide } from '@/components/board/BlueprintStageDeck.vue'
import BoardBarList, { type BoardBarItem } from '@/components/board/BoardBarList.vue'
import KpiSparkline from '@/components/board/KpiSparkline.vue'
import OrbitRing, { type OrbitItem } from '@/components/design/OrbitRing.vue'
import CardSpotlight from '@/components/inspira/ui/card-spotlight/CardSpotlight.vue'
import FlickeringGrid from '@/components/inspira/ui/flickering-grid/FlickeringGrid.vue'
import DotGridLoader from '@/components/motion/DotGridLoader.vue'
import GlassTabs from '@/components/motion/GlassTabs.vue'
import OpticalClickSpark from '@/components/motion/OpticalClickSpark.vue'
import PrerequisiteGraph from '@/components/PrerequisiteGraph.vue'
import GrowthAnalyticsSection from '@/components/GrowthAnalyticsSection.vue'
const PracticeSheetDrawer = defineAsyncComponent(() => import('@/components/PracticeSheetDrawer.vue'))

const router = useRouter()
const subjectStore = useSubjectStore()
const { isMobile } = useViewport()
const loading = ref(true)
const overview = ref<MasteryOverview | null>(null)
const trend = ref<MasteryTrendPoint[]>([])
const profile = ref<LearnerProfileOverview | null>(null)

const stageMode = ref<'bento' | 'deck'>('bento')
const deckIndex = ref(0)
const chapterViewMode = ref<'bar' | 'orbit'>('bar')
const focusedChapter = ref<{ chapter: string; mastery: number } | null>(null)
const vernierTarget = ref<60 | 80>(80)
const calibrating = ref(false)
let calibTimer: number | null = null

const deepTab = ref<'rings' | 'prediction' | 'growth'>('rings')
const deepSlideDir = ref<'slide-next' | 'slide-prev'>('slide-next')
const DEEP_ORDER: Record<'rings' | 'prediction' | 'growth', number> = {
  rings: 0,
  prediction: 1,
  growth: 2
}

function setDeepTab(next: string) {
  const target = next as 'rings' | 'prediction' | 'growth'
  if (target === deepTab.value) return
  deepSlideDir.value = DEEP_ORDER[target] >= DEEP_ORDER[deepTab.value] ? 'slide-next' : 'slide-prev'
  deepTab.value = target
}

const trendViewMode = ref<'envelope' | 'topics'>('envelope')
const hoveredExamIdx = ref<number | null>(null)

const rawTitle = computed(() =>
  subjectStore.activePack ? `${subjectStore.activePack.name}学情诊断台` : '全学段多学科学情诊断台'
)
const decodedTitle = useScramble(() => rawTitle.value, 620)

const uploadMagnetRef = ref<HTMLElement | null>(null)
const teleRef0 = ref<HTMLElement | null>(null)
const teleRef1 = ref<HTMLElement | null>(null)
const teleRef2 = ref<HTMLElement | null>(null)
useMagnetic(() => uploadMagnetRef.value, 0.16)
useTilt(() => teleRef0.value, 2.8)
useTilt(() => teleRef1.value, 2.8)
useTilt(() => teleRef2.value, 3.2)

const deckSlides = computed<StageSlide[]>(() => [
  {
    key: 'diagnostic',
    code: '第 01 屏',
    title: '蓝晒主诊断仪与 3D 星核',
    subtitle: '综合掌握度游标标尺 · 交互式考点球体 · 今日优先行动',
    tone: 'cyan'
  },
  {
    key: 'topology',
    code: '第 02 屏',
    title: '章节拓扑星环与薄弱队列',
    subtitle: '可拖拽 3D 章节星环 · 考纲权重排序 · 点击直达先修根因链',
    tone: 'vermilion'
  },
  {
    key: 'sandbox',
    code: '第 03 屏',
    title: '可校准预测与反事实沙盘',
    subtitle: '90% 置信区间 · ECE 校准误差 · 先修补齐跃升推演',
    tone: 'cyan'
  },
  {
    key: 'growth',
    code: '第 04 屏',
    title: '闭环圆环与 90 天成长档案',
    subtitle: '学习活跃热力图 · 多卷成长对比 · AI 考前冲刺评语',
    tone: 'teal'
  }
])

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

let predictionRequest: Promise<void> | null = null

function loadPrediction(): Promise<void> {
  if (predictionRequest) return predictionRequest
  predictionRequest = (async () => {
    try {
      prediction.value = await api.getPrediction(subjectStore.activeSubject)
    } catch {
      prediction.value = null
    }
  })().finally(() => {
    predictionRequest = null
  })
  return predictionRequest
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

async function handleMobileShareDashboard() {
  triggerHaptic('light')
  const topWeak = overview.value?.weakTopList?.[0]
  const text = topWeak
    ? `【知阅启思】${subjectStore.activeLabel}综合掌握度 ${masteryPct.value.toFixed(1)}%，当前重点突破「${topWeak.kpName}」（待复习 ${overview.value?.dueReviewCount ?? 0} 题）。`
    : `【知阅启思】${subjectStore.activeLabel}综合掌握度 ${masteryPct.value.toFixed(1)}%，已归档 ${archivedTasks.value} 份试卷。`
  const outcome = await shareStudySummary({ title: '知阅启思 · 今日学情速报', text })
  if (outcome === 'shared') {
    triggerHaptic('success')
    toast.success('已调起系统分享')
  } else if (outcome === 'copied') {
    triggerHaptic('success')
    toast.success('学情速报已复制，可直接粘贴发送')
  }
}

const masteryPct = computed(() => Math.round((overview.value?.overallMastery ?? 0) * 1000) / 10)
// 归档卷/题与校对闭环一律取 /profile/overview 的真实统计；
// overview 里的 analyzedTasks/totalQuestions 是前端按掌握度分布估的，会和历史列表对不上。
const archivedTasks = computed(() => profile.value?.stats?.totalTasks ?? overview.value?.analyzedTasks ?? 0)
const archivedQuestions = computed(() => profile.value?.stats?.totalQuestions ?? overview.value?.totalQuestions ?? 0)
const reviewedRatePct = computed(() => {
  const stats = profile.value?.stats
  if (stats && stats.totalQuestions > 0) {
    return Math.round((stats.reviewedCount / stats.totalQuestions) * 100)
  }
  return Math.round((overview.value?.reviewedRate ?? 0) * 100)
})
const vernierDelta = computed(() => Math.round((masteryPct.value - vernierTarget.value) * 10) / 10)
const masteryTone = computed(() => {
  if (masteryPct.value < 50) return 'vermilion'
  if (masteryPct.value < 75) return 'amber'
  return 'cyan'
})
const MOBILE_ARC_LEN = Math.PI * 46
const mobileArcOffset = computed(
  () => MOBILE_ARC_LEN * (1 - Math.max(0, Math.min(100, masteryPct.value)) / 100)
)
const mobileGaugeColor = computed(() =>
  masteryTone.value === 'vermilion' ? '#F43F5E' : masteryTone.value === 'amber' ? '#F59E0B' : '#38BDF8'
)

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

const coreNodes = computed<BlueprintNode[]>(() => {
  if (!overview.value) return []
  const weakNodes: BlueprintNode[] = (overview.value.weakTopList || []).slice(0, 5).map((w) => ({
    id: w.kpCode,
    label: w.kpName,
    value: w.mastery * 100,
    kind: 'weak',
    sub: w.chapter,
    badge: `权重 ${w.examWeight.toFixed(2)}`
  }))
  const chapterNodes: BlueprintNode[] = (overview.value.chapterDistribution || []).slice(0, 7).map((c) => ({
    id: `chap:${c.chapter}`,
    label: c.chapter,
    value: c.mastery * 100,
    kind: 'chapter'
  }))
  return [...weakNodes, ...chapterNodes]
})

function onCoreNodeSelect(node: BlueprintNode) {
  if (node.kind === 'weak') {
    void openKpGraph(node.id, node.label)
    return
  }
  focusedChapter.value = { chapter: node.label, mastery: node.value }
  toast.info(`已聚焦章节「${node.label}」（掌握度 ${Math.round(node.value)}%）`)
}

const orbitChapterItems = computed<OrbitItem[]>(() =>
  (overview.value?.chapterDistribution || []).map((c) => ({
    id: c.chapter,
    label: c.chapter.length > 7 ? `${c.chapter.slice(0, 7)}…` : c.chapter,
    sub: c.chapter,
    value: Math.round(c.mastery * 100)
  }))
)

function onOrbitSelect(item: OrbitItem) {
  focusedChapter.value = { chapter: item.sub || item.label, mastery: item.value }
}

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
      value: reviewedRatePct.value,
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

const CHART_PALETTE = {
  blue: '#4BA3E3',
  blueMuted: '#3B7DB8',
  teal: '#3DA599',
  ochre: '#D4A24C',
  coral: '#F43F5E',
  slate: '#7D95B2',
  grid: 'rgba(125, 149, 178, 0.14)',
  axis: '#293D54',
  track: 'rgba(125, 149, 178, 0.12)'
}

const DARK_TOOLTIP = {
  backgroundColor: 'rgba(18, 28, 41, 0.96)',
  borderColor: '#2E435C',
  borderWidth: 1,
  padding: [8, 12],
  textStyle: { color: '#E2EDF8', fontSize: 12 }
}

function highlightPieSlice(name: string) {
  pieChart?.dispatchAction({ type: 'highlight', seriesIndex: 0, name })
}

function downplayPieSlice() {
  pieChart?.dispatchAction({ type: 'downplay', seriesIndex: 0 })
}

function ensureChartInstance(el: HTMLElement, existing: EChartsType | null): EChartsType {
  // useDirtyRect：只重绘发生变化的区域，动画期间不必整块画布重绘（文字光栅化是大头）
  const initOpts = { renderer: 'canvas' as const, useDirtyRect: true }
  if (existing && existing.getDom() !== el) {
    existing.dispose()
    return echarts.init(el, undefined, initOpts)
  }
  return existing || echarts.init(el, undefined, initOpts)
}

function renderCharts() {
  if (!overview.value || stageMode.value !== 'bento') return

  /* 1. 竖向轨道柱状图 */
  if (chapterViewMode.value === 'bar' && barRef.value) {
    const needClickBind = !barChart || barChart.getDom() !== barRef.value
    barChart = ensureChartInstance(barRef.value, barChart)
    if (needClickBind) {
      barChart.on('click', (params: unknown) => {
        const idx = (params as { dataIndex?: number })?.dataIndex
        const chapters = overview.value?.chapterDistribution || []
        if (typeof idx === 'number' && chapters[idx]) {
          focusedChapter.value = {
            chapter: chapters[idx].chapter,
            mastery: Math.round(chapters[idx].mastery * 100)
          }
        }
      })
    }
    barChart.clear()
    const chapters = overview.value.chapterDistribution
    barChart.setOption({
      animationDuration: 300,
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

  /* 2. 极简细环图 */
  if (pieRef.value) {
    pieChart = ensureChartInstance(pieRef.value, pieChart)
    pieChart.clear()
    const errs = overview.value.errorTypeDistribution
    pieChart.setOption({
      animationDuration: 300,
      tooltip: { ...DARK_TOOLTIP, trigger: 'item', formatter: '{b}：{c} 题 ({d}%)' },
      color: [CHART_PALETTE.blue, CHART_PALETTE.ochre, CHART_PALETTE.coral, CHART_PALETTE.teal, CHART_PALETTE.slate],
      series: [
        {
          type: 'pie',
          radius: ['64%', '79%'],
          center: ['50%', '50%'],
          itemStyle: { borderColor: '#1B2736', borderWidth: 2.5, borderRadius: 3 },
          label: { show: false },
          emphasis: { scaleSize: 5 },
          data: errs.map((e) => ({ name: e.type, value: e.count }))
        }
      ]
    })
  }

  /* 3. 高级多维演进图 */
  if (lineRef.value && trend.value.length) {
    const needPointerBind = !lineChart || lineChart.getDom() !== lineRef.value
    lineChart = ensureChartInstance(lineRef.value, lineChart)
    if (needPointerBind) {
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
      animationDuration: 300,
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

function onChapterViewEntered() {
  void nextTick(() => {
    renderCharts()
    handleResize()
  })
}

/* 窗口缩放会连续触发大量 resize 事件，ECharts 每次 resize 都要重算 transform 与画布尺寸；
   用 rAF 合并到每帧最多一次，视觉结果完全一致但省掉成批的重算。 */
let resizeRaf = 0
function handleResize() {
  if (resizeRaf) return
  resizeRaf = requestAnimationFrame(() => {
    resizeRaf = 0
    barChart?.resize()
    pieChart?.resize()
    lineChart?.resize()
  })
}

function triggerCalibrationSweep() {
  calibrating.value = false
  if (calibTimer) window.clearTimeout(calibTimer)
  void nextTick(() => {
    calibrating.value = true
    calibTimer = window.setTimeout(() => {
      calibrating.value = false
    }, 520)
  })
}

let dashboardRequest: Promise<void> | null = null

/* 看板接口挂了时概览/趋势/热力图全空，若不区分就会被读成「今天还没学习」 */
const { error: loadError, capture: captureLoadError, clear: clearLoadError } = useLoadError('加载学情看板失败')

function loadDashboard(): Promise<void> {
  if (dashboardRequest) return dashboardRequest
  dashboardRequest = (async () => {
    loading.value = true
    profile.value = null
    focusedChapter.value = null
    clearLoadError()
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
      captureLoadError(err, '加载学情看板失败')
      toast.error(err instanceof Error ? err.message : '加载学情看板失败')
    } finally {
      loading.value = false
      await nextTick()
      renderCharts()
    }
  })().finally(() => {
    dashboardRequest = null
  })
  return dashboardRequest
}

const viewActive = ref(true)
let dirtyOnActivate = false

watch(
  () => subjectStore.activeSubject,
  () => {
    whatIf.value = null
    whatIfCode.value = ''
    triggerCalibrationSweep()
    if (!viewActive.value) {
      dirtyOnActivate = true
      return
    }
    void loadDashboard()
    void loadPrediction()
  }
)

watch(trendViewMode, () => nextTick(() => renderCharts()))
watch(stageMode, async (mode) => {
  if (mode === 'bento') {
    await nextTick()
    renderCharts()
    handleResize()
  }
})

onMounted(() => {
  viewActive.value = true
  window.addEventListener('resize', handleResize)
  void loadDashboard()
  void loadPrediction()
})

onActivated(() => {
  viewActive.value = true
  window.addEventListener('resize', handleResize)
  dirtyOnActivate = false
  void loadDashboard()
  void loadPrediction()
})

onDeactivated(() => {
  viewActive.value = false
  window.removeEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  releaseViewport()
  viewActive.value = false
  if (calibTimer) window.clearTimeout(calibTimer)
  if (resizeRaf) cancelAnimationFrame(resizeRaf)
  resizeRaf = 0
  window.removeEventListener('resize', handleResize)
  barChart?.dispose()
  pieChart?.dispose()
  lineChart?.dispose()
})
</script>

<template>
  <OpticalClickSpark>
    <div class="page-container" v-loading="loading">
      <LoadErrorState
        v-if="!loading && loadError"
        style="margin-bottom: 14px"
        :message="loadError"
        title="学情看板数据没能加载出来"
        @retry="loadDashboard()"
      />
      <!-- 学科切换校准扫描线 -->
      <div v-if="calibrating" class="calibration-sweep" aria-hidden="true" />

      <!-- 桌面端重视觉底纹、顶栏与双模式工作台（手机端直接卸载以保流畅） -->
      <template v-if="!isMobile">
      <!-- 科技底纹：极淡的青色像素栅格 -->
      <div class="tech-bg" aria-hidden="true">
        <FlickeringGrid
          :square-size="4"
          :grid-gap="7"
          :flicker-chance="0.14"
          color="#38BDF8"
          :max-opacity="0.18"
          class="tech-bg__grid"
        />
      </div>

      <!-- 顶栏：蓝晒光学实验室抬头 + 舞台模式切换 -->
      <header class="page-header optical-frame">
        <div class="header-left-row">
          <DotGridLoader :size="30" :grid="6" />
          <div>
            <div class="telemetry-tag">
              {{ subjectStore.activeLabel }} · {{ todayLabel }}
            </div>
            <h1 class="page-header__title">{{ decodedTitle }}</h1>
            <p class="page-header__subtitle">
              今日记录 {{ todayEvents }} 次学习事件 · 贝叶斯冷启动平滑 + 指数滑动融合 · 点击任意节点可沿先修链溯源
            </p>
          </div>
        </div>
        <div class="head-btns">
          <div class="stage-switch" role="group" aria-label="看板视图模式">
            <button
              type="button"
              :class="{ active: stageMode === 'bento' }"
              @click="stageMode = 'bento'"
            >
              <LayoutGrid :size="12" />精密看板
            </button>
            <button
              type="button"
              :class="{ active: stageMode === 'deck' }"
              @click="stageMode = 'deck'"
            >
              <Box :size="12" />3D 剧场
            </button>
          </div>

          <el-button size="small" @click="sheetOpen = true">
            <FileText :size="13" style="margin-right: 5px" />复习卷 / Anki
          </el-button>
          <el-button size="small" data-spark="vermilion" @click="router.push('/review')">
            <Clock3 :size="13" style="margin-right: 5px" />待复习 ({{ overview?.dueReviewCount ?? 0 }})
          </el-button>
          <span ref="uploadMagnetRef" class="magnet-wrap">
            <el-button size="small" type="primary" @click="router.push('/upload')">
              <FileUp :size="13" style="margin-right: 5px" />上传新试卷
            </el-button>
          </span>
        </div>
      </header>

      <!-- ======================== 模式 A：精密 Bento 蓝晒诊断台 ======================== -->
      <template v-if="overview && stageMode === 'bento'">
        <!-- 首屏非对称主诊断仪 + 右侧 3 张 3D 倾角遥测卡 -->
        <section class="hero-console">
          <div class="hero-instrument optical-frame">
            <div class="instrument-left">
              <div class="inst-top">
                <span class="telemetry-tag">综合学情诊断</span>
                <span
                  v-if="masteryDelta !== null"
                  class="inst-delta num-tabular"
                  :class="{ down: masteryDelta < 0 }"
                >
                  {{ masteryDelta >= 0 ? '▲ +' : '▼ ' }}{{ masteryDelta.toFixed(1) }}%
                </span>
              </div>

              <div class="inst-score-row num-tabular">
                <div class="inst-val" :class="`inst-val--${masteryTone}`">
                  <AnimatedNumber :value="overview.overallMastery * 100" :decimals="1" /><span>%</span>
                </div>
                <KpiSparkline :data="masterySpark" color="#38BDF8" :width="96" :height="28" />
              </div>

              <!-- 交互式游标刻度尺（可切换 60% 达标线 / 80% 优良线） -->
              <div class="vernier-box">
                <div class="vernier-head num-tabular">
                  <span>游标基准校准</span>
                  <div class="vernier-targets">
                    <button
                      type="button"
                      :class="{ active: vernierTarget === 60 }"
                      @click="vernierTarget = 60"
                    >
                      60% 达标
                    </button>
                    <button
                      type="button"
                      :class="{ active: vernierTarget === 80 }"
                      @click="vernierTarget = 80"
                    >
                      80% 优良
                    </button>
                  </div>
                </div>
                <div class="vernier-track">
                  <div
                    class="vernier-fill"
                    :style="{ width: `${Math.min(100, Math.max(2, masteryPct))}%` }"
                  />
                  <span
                    class="vernier-target-pin"
                    :style="{ left: `${vernierTarget}%` }"
                    aria-hidden="true"
                  />
                  <span
                    class="vernier-needle"
                    :style="{ left: `${Math.min(99, Math.max(1, masteryPct))}%` }"
                    aria-hidden="true"
                  />
                </div>
                <div class="vernier-scale num-tabular">
                  <span>0</span>
                  <span :class="{ active: vernierTarget === 60 }">60 达标</span>
                  <span :class="{ active: vernierTarget === 80 }">80 优良</span>
                  <span>100</span>
                </div>
                <div class="vernier-status num-tabular">
                  <template v-if="vernierDelta >= 0">
                    已高于 {{ vernierTarget }}% 基准线 <strong class="up">+{{ vernierDelta.toFixed(1) }}%</strong>
                  </template>
                  <template v-else>
                    距 {{ vernierTarget }}% 基准线尚差 <strong class="down">{{ Math.abs(vernierDelta).toFixed(1) }}%</strong>
                  </template>
                </div>
              </div>

              <!-- 朱砂批阅首要靶点 -->
              <button
                v-if="topTarget"
                type="button"
                class="vermilion-focus"
                data-spark="vermilion"
                @click="openKpGraph(topTarget.kpCode, topTarget.kpName)"
              >
                <span class="red-stamp">朱砂根因</span>
                <span class="vf-copy">
                  <strong>{{ topTarget.kpName }}</strong>
                  <span>掌握 {{ Math.round(topTarget.mastery * 100) }}% · 权重 {{ topTarget.examWeight.toFixed(2) }}</span>
                </span>
                <span class="vf-cta">
                  溯源 <ArrowRight :size="12" />
                </span>
              </button>
              <div v-else class="vermilion-focus vermilion-focus--calm">
                <span class="telemetry-tag">状态良好</span>
                <span class="vf-copy">
                  <strong>当前学科暂无红色薄弱靶点</strong>
                  <span>上传并解析一份试卷后将自动标定根因节点</span>
                </span>
              </div>
            </div>

            <div class="instrument-core">
              <BlueprintCore3D
                :mastery="masteryPct"
                :nodes="coreNodes"
                :active="viewActive && stageMode === 'bento'"
                @select="onCoreNodeSelect"
              />
            </div>
          </div>

          <!-- 右侧 3 张紧凑 3D 倾角遥测卡 -->
          <div class="telemetry-stack num-tabular">
            <div ref="teleRef0" class="tele-tilt">
              <CardSpotlight
                class="tele-card optical-frame"
                :gradient-size="200"
                gradient-color="#38BDF8"
                :gradient-opacity="0.24"
              >
                <div class="tele-head">
                  <span class="telemetry-tag">01 归档档案</span>
                  <span class="tele-chip">账号独立隔离</span>
                </div>
                <div class="tele-main">
                  <div class="tele-val">
                    <AnimatedNumber :value="archivedTasks" /><span>卷</span>
                    <em class="kpi-slash">/</em>
                    <AnimatedNumber :value="archivedQuestions" /><span>题</span>
                  </div>
                  <KpiSparkline :data="[12, 22, 31, 40, 49, archivedQuestions || 58]" color="#7D95B2" :width="72" :height="22" />
                </div>
                <div class="tele-sub">
                  {{
                    subjectStore.activePack
                      ? `${subjectStore.activePack.kpCount} 考点实时加权`
                      : `${subjectStore.packs.reduce((s, p) => s + p.kpCount, 0).toLocaleString()} 多学科考点`
                  }}
                </div>
              </CardSpotlight>
            </div>

            <div ref="teleRef1" class="tele-tilt">
              <CardSpotlight
                class="tele-card optical-frame"
                :gradient-size="200"
                gradient-color="#2DD4BF"
                :gradient-opacity="0.24"
              >
                <div class="tele-head">
                  <span class="telemetry-tag">02 校对闭环</span>
                  <span class="tele-chip tele-chip--teal">校对极速重算</span>
                </div>
                <div class="tele-main">
                  <div class="tele-val tele-val--teal">
                    <AnimatedNumber :value="reviewedRatePct" /><span>%</span>
                  </div>
                  <KpiSparkline :data="[68, 74, 79, 84, 87, reviewedRatePct]" color="#2DD4BF" :width="76" :height="22" />
                </div>
                <div class="tele-sub">低置信 OCR 支持直接文本改写并重跑归因</div>
              </CardSpotlight>
            </div>

            <div ref="teleRef2" class="tele-tilt" data-spark="vermilion" @click="router.push('/review')">
              <CardSpotlight
                class="tele-card tele-card--clickable optical-frame optical-frame--vermilion"
                :gradient-size="200"
                gradient-color="#F43F5E"
                :gradient-opacity="0.28"
              >
                <div class="tele-head">
                  <span class="telemetry-tag telemetry-tag--vermilion">
                    <span class="beacon-pulse" aria-hidden="true" />
                    03 FSRS 待复习
                  </span>
                  <ArrowRight :size="13" class="tele-arrow" />
                </div>
                <div class="tele-main">
                  <div class="tele-val tele-val--coral">
                    <AnimatedNumber :value="overview.dueReviewCount" /><span>题</span>
                  </div>
                  <KpiSparkline :data="[11, 9, 8, 6, 5, Math.max(1, overview.dueReviewCount)]" color="#F43F5E" :width="76" :height="22" />
                </div>
                <div class="tele-sub">按遗忘曲线优先级排序 · 点击进入复习牌堆</div>
              </CardSpotlight>
            </div>
          </div>
        </section>

        <!-- 主视口 Bento 行 1：左侧 章节柱图 ⇄ 3D 星环切换 + 右侧 今日优先行动 & 错因环图 -->
        <section class="bento-row bento-row--primary">
          <div class="panel optical-frame">
            <div class="panel-head">
              <div>
                <h2 class="panel-title">各章节掌握度分布</h2>
                <p class="panel-sub">点击柱条或 3D 星环节点可聚焦章节 · 薄弱（&lt;50%）以朱砂红标出</p>
              </div>
              <div class="mini-seg">
                <button
                  type="button"
                  :class="{ active: chapterViewMode === 'bar' }"
                  @click="chapterViewMode = 'bar'"
                >
                  轨道柱图
                </button>
                <button
                  type="button"
                  :class="{ active: chapterViewMode === 'orbit' }"
                  @click="chapterViewMode = 'orbit'"
                >
                  3D 星环
                </button>
              </div>
            </div>

            <Transition name="view-flip" mode="out-in" @after-enter="onChapterViewEntered">
              <div v-if="chapterViewMode === 'bar'" key="bar" class="chart-wrap">
                <div ref="barRef" class="chart-box-tall" />
                <p v-if="!overview.chapterDistribution?.length" class="chart-empty">
                  当前学科暂无章节数据，上传并解析一份试卷后自动生成
                </p>
              </div>
              <div v-else key="orbit" class="orbit-stage">
                <OrbitRing
                  v-if="orbitChapterItems.length"
                  :items="orbitChapterItems"
                  :active="viewActive && stageMode === 'bento' && chapterViewMode === 'orbit'"
                  @select="onOrbitSelect"
                />
                <p v-else class="chart-empty chart-empty--inline">当前学科暂无章节数据</p>
              </div>
            </Transition>

            <Transition name="tip-fade">
              <div v-if="focusedChapter" class="chapter-focus-bar num-tabular">
                <span class="telemetry-tag">当前聚焦</span>
                <strong>{{ focusedChapter.chapter }}</strong>
                <span
                  class="pill-badge"
                  :class="focusedChapter.mastery < 50 ? 'pill-badge--vermilion' : focusedChapter.mastery < 70 ? 'pill-badge--amber' : 'pill-badge--jade'"
                >
                  掌握度 {{ Math.round(focusedChapter.mastery) }}%
                </span>
                <button type="button" class="focus-clear" title="清除聚焦" @click="focusedChapter = null">
                  <X :size="12" />
                </button>
              </div>
            </Transition>
          </div>

          <div class="right-stack">
            <div class="panel panel--compact optical-frame">
              <div class="panel-head panel-head--tight">
                <div>
                  <h2 class="panel-title">今日优先行动</h2>
                </div>
                <span class="panel-meta">{{ todayPlan ? formatDayLabel(todayPlan.day) : '推荐路径' }}</span>
              </div>
              <div class="action-list">
                <button type="button" class="action-row" data-spark="vermilion" @click="router.push('/review')">
                  <span class="action-code num-tabular">A1</span>
                  <span class="action-dot action-dot--coral" />
                  <span class="action-text">
                    <strong>{{ overview.dueReviewCount > 0 ? `清空 ${overview.dueReviewCount} 道 FSRS 待复习` : '今日复习已清空' }}</strong>
                    <span>{{ overview.dueReviewCount > 0 ? '约 10 分钟一轮' : '可做同考点变式巩固' }}</span>
                  </span>
                  <ArrowRight :size="13" class="action-arrow" />
                </button>

                <button v-if="topTarget" type="button" class="action-row" @click="openKpGraph(topTarget.kpCode, topTarget.kpName)">
                  <span class="action-code num-tabular">A2</span>
                  <span class="action-dot action-dot--blue" />
                  <span class="action-text">
                    <strong>攻克「{{ topTarget.kpName }}」</strong>
                    <span>掌握 {{ Math.round(topTarget.mastery * 100) }}% · 沿先修链补上游</span>
                  </span>
                  <ArrowRight :size="13" class="action-arrow" />
                </button>

                <button v-if="todayPlan" type="button" class="action-row" @click="router.push('/profile')">
                  <span class="action-code num-tabular">A3</span>
                  <span class="action-dot action-dot--teal" />
                  <span class="action-text">
                    <strong>{{ todayPlan.focus }}</strong>
                    <span>{{ todayPlanChecked ? '今日已打卡' : `${todayPlan.estMinutes} 分钟 · ${todayPlan.targetKp}` }}</span>
                  </span>
                  <ArrowRight :size="13" class="action-arrow" />
                </button>
              </div>
            </div>

            <div class="panel panel--compact optical-frame">
              <div class="panel-head panel-head--tight">
                <div>
                  <h2 class="panel-title">错题成因结构</h2>
                </div>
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
                  <li
                    v-for="(err, idx) in overview.errorTypeDistribution"
                    :key="err.type"
                    class="legend-item"
                    @mouseenter="highlightPieSlice(err.type)"
                    @mouseleave="downplayPieSlice"
                  >
                    <span
                      class="legend-swatch"
                      :style="{
                        background: ['#4BA3E3', '#D4A24C', '#F43F5E', '#3DA599', '#7D95B2'][idx % 5]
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

        <!-- Bento 行 2：左侧演进趋势 + 右侧薄弱考点优先级条形榜 -->
        <section class="bento-row">
          <div class="panel optical-frame">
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

          <div class="panel optical-frame">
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

        <!-- 底部深度分析区：GlassTabs + 方向感知翻页过渡 -->
        <section class="panel optical-frame deep-panel">
          <div class="deep-head">
            <div class="deep-title-wrap">
              <span class="telemetry-tag">深度分析</span>
              <GlassTabs
                :model-value="deepTab"
                :options="[
                  { value: 'rings', label: '学情闭环活动圆环' },
                  { value: 'prediction', label: '可校准预测与先修沙盘' },
                  { value: 'growth', label: '90 天学习热力图与多卷对比' }
                ]"
                size="sm"
                @update:model-value="setDeepTab"
              />
            </div>
            <div v-if="deepTab === 'prediction' && prediction" class="calib-inline num-tabular" :title="prediction.calibration.note">
              <span>校准误差 ECE</span>
              <strong>{{ prediction.calibration.samples ? pct(prediction.calibration.ece) : '—' }}</strong>
              <span>· {{ prediction.calibration.samples }} 条样本</span>
            </div>
          </div>

          <Transition :name="deepSlideDir" mode="out-in">
            <div v-if="deepTab === 'rings'" key="rings" class="deep-body">
              <ActivityRings :rings="activityRings" :size="152" />
            </div>

            <div v-else-if="deepTab === 'prediction'" key="prediction" class="deep-body">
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
                    <!-- 推演进度对比双层条 -->
                    <div class="whatif-gauge" aria-hidden="true">
                      <div
                        class="whatif-gauge__proj"
                        :style="{ width: `${Math.min(100, Math.round(whatIf.projected * 100))}%` }"
                      />
                      <div
                        class="whatif-gauge__now"
                        :style="{ width: `${Math.min(100, Math.round(whatIf.current * 100))}%` }"
                      />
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

            <div v-else key="growth" class="deep-body">
              <GrowthAnalyticsSection :subject="subjectStore.activeSubject" />
            </div>
          </Transition>
        </section>
      </template>

      <!-- ======================== 模式 B：3D 剧场透视翻页模式 ======================== -->
      <section v-else-if="overview && stageMode === 'deck'" class="deck-shell">
        <BlueprintStageDeck v-model="deckIndex" :slides="deckSlides">
          <template #slide-0>
            <div class="deck-grid-hero">
              <div class="deck-col-main">
                <div class="inst-score-row num-tabular">
                  <div class="inst-val" :class="`inst-val--${masteryTone}`">
                    <AnimatedNumber :value="overview.overallMastery * 100" :decimals="1" /><span>%</span>
                  </div>
                  <span v-if="masteryDelta !== null" class="inst-delta num-tabular" :class="{ down: masteryDelta < 0 }">
                    {{ masteryDelta >= 0 ? '▲ +' : '▼ ' }}{{ masteryDelta.toFixed(1) }}%
                  </span>
                </div>
                <div class="deck-metrics-row num-tabular">
                  <div class="dm-pill"><span>归档卷/题</span><strong>{{ archivedTasks }} / {{ archivedQuestions }}</strong></div>
                  <div class="dm-pill"><span>校对闭环</span><strong>{{ reviewedRatePct }}%</strong></div>
                  <div class="dm-pill dm-pill--red"><span>待复习</span><strong>{{ overview.dueReviewCount }} 题</strong></div>
                </div>
                <div class="action-list">
                  <button type="button" class="action-row" data-spark="vermilion" @click="router.push('/review')">
                    <span class="action-code num-tabular">A1</span>
                    <span class="action-dot action-dot--coral" />
                    <span class="action-text">
                      <strong>{{ overview.dueReviewCount > 0 ? `清空 ${overview.dueReviewCount} 道 FSRS 待复习` : '今日复习已清空' }}</strong>
                      <span>点击直接进入间隔复习牌堆</span>
                    </span>
                    <ArrowRight :size="13" class="action-arrow" />
                  </button>
                  <button v-if="topTarget" type="button" class="action-row" @click="openKpGraph(topTarget.kpCode, topTarget.kpName)">
                    <span class="action-code num-tabular">A2</span>
                    <span class="action-dot action-dot--blue" />
                    <span class="action-text">
                      <strong>攻克「{{ topTarget.kpName }}」</strong>
                      <span>掌握 {{ Math.round(topTarget.mastery * 100) }}% · 点击查看先修链</span>
                    </span>
                    <ArrowRight :size="13" class="action-arrow" />
                  </button>
                </div>
              </div>
              <div class="deck-core-box">
                <BlueprintCore3D
                  :mastery="masteryPct"
                  :nodes="coreNodes"
                  :active="viewActive && stageMode === 'deck' && deckIndex === 0"
                  @select="onCoreNodeSelect"
                />
              </div>
            </div>
          </template>

          <template #slide-1>
            <div class="deck-grid-two">
              <div class="deck-subcard">
                <div class="telemetry-tag">章节星环 · 拖拽旋转</div>
                <OrbitRing
                  v-if="orbitChapterItems.length"
                  :items="orbitChapterItems"
                  :active="viewActive && stageMode === 'deck' && deckIndex === 1"
                  @select="onOrbitSelect"
                />
                <p v-else class="chart-empty chart-empty--inline">当前学科暂无章节数据</p>
              </div>
              <div class="deck-subcard">
                <div class="telemetry-tag">薄弱优先队列 · 点击看根因</div>
                <BoardBarList
                  v-if="weakBarItems.length"
                  style="margin-top: 8px"
                  :items="weakBarItems"
                  @select="(item) => openKpGraph(item.id, item.title)"
                />
                <p v-else class="chart-empty chart-empty--inline">暂无薄弱考点</p>
              </div>
            </div>
          </template>

          <template #slide-2>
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
                    掌握度 {{ pct(item.mastery) }} · 区间 {{ pct(item.lower) }}–{{ pct(item.upper) }}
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
                  <div class="whatif-gauge" aria-hidden="true">
                    <div class="whatif-gauge__proj" :style="{ width: `${Math.min(100, Math.round(whatIf.projected * 100))}%` }" />
                    <div class="whatif-gauge__now" :style="{ width: `${Math.min(100, Math.round(whatIf.current * 100))}%` }" />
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
                </template>
                <div v-else class="whatif-placeholder">
                  <GitBranch :size="15" style="color: #4ba3e3" />
                  <p>点击左侧任意知识点，模拟将上游先修补至 {{ pct(0.8) }} 后的预期掌握度跃升。</p>
                </div>
              </div>
            </div>
            <p v-else class="pred-empty">完成一次试卷归因后生成预测与沙盘模拟。</p>
          </template>

          <template #slide-3>
            <div class="deck-growth-wrap">
              <ActivityRings :rings="activityRings" :size="128" />
              <GrowthAnalyticsSection :subject="subjectStore.activeSubject" />
            </div>
          </template>
        </BlueprintStageDeck>
      </section>
      </template>

      <!-- ======================== 移动端轻盈蓝晒焦点视图（≤640px） ======================== -->
      <div v-if="isMobile" class="m-dash">
        <section v-if="overview" class="m-hero-card">
          <div class="m-hero-top">
            <span class="m-eyebrow">{{ subjectStore.activeLabel }} · 今日学情</span>
            <div style="display: inline-flex; align-items: center; gap: 6px">
              <span v-if="masteryDelta !== null" class="inst-delta num-tabular" :class="{ down: masteryDelta < 0 }">
                {{ masteryDelta >= 0 ? '▲ +' : '▼ ' }}{{ masteryDelta.toFixed(1) }}%
              </span>
              <button type="button" class="m-share-pill" @click="handleMobileShareDashboard">
                <Share2 :size="12" />分享
              </button>
            </div>
          </div>
          <div class="m-score-row num-tabular">
            <div class="m-gauge-wrap">
              <svg class="m-gauge-svg" viewBox="0 0 120 74" aria-hidden="true">
                <path
                  d="M 14 62 A 46 46 0 0 1 106 62"
                  fill="none"
                  stroke="rgba(56, 86, 118, 0.35)"
                  stroke-width="6.5"
                  stroke-linecap="round"
                />
                <path
                  d="M 14 62 A 46 46 0 0 1 106 62"
                  fill="none"
                  :stroke="mobileGaugeColor"
                  stroke-width="6.5"
                  stroke-linecap="round"
                  :stroke-dasharray="MOBILE_ARC_LEN"
                  :stroke-dashoffset="mobileArcOffset"
                />
                <line x1="72.7" y1="23" x2="75.5" y2="14.4" stroke="rgba(148, 163, 184, 0.55)" stroke-width="1.2" />
                <line x1="93.2" y1="37.9" x2="100.5" y2="32.6" stroke="rgba(56, 189, 248, 0.65)" stroke-width="1.2" />
              </svg>
              <div class="m-gauge-readout">
                <div class="m-score-val" :class="`inst-val--${masteryTone}`">{{ masteryPct.toFixed(1) }}<span>%</span></div>
                <span class="m-gauge-caption">综合掌握度</span>
              </div>
            </div>
            <div class="m-kpi-pills">
              <div class="m-kpi-pill"><span>归档卷/题</span><strong>{{ archivedTasks }} / {{ archivedQuestions }}</strong></div>
              <div class="m-kpi-pill"><span>校对闭环</span><strong>{{ reviewedRatePct }}%</strong></div>
            </div>
          </div>
          <div class="m-hero-actions">
            <button type="button" class="m-btn m-btn--primary" @click="router.push('/upload')">
              <FileUp :size="16" />拍卷诊断
            </button>
            <button type="button" class="m-btn m-btn--ghost" @click="router.push('/review')">
              <Clock3 :size="16" />今日复习 ({{ overview.dueReviewCount }})
            </button>
          </div>
        </section>

        <section v-else-if="!loading && !loadError" class="m-empty-card">
          <strong>还没有学习诊断数据</strong>
          <p>用手机拍一张试卷或手写笔记，30 秒生成错题归因与复习队列。</p>
          <button type="button" class="m-btn m-btn--primary" @click="router.push('/upload')">
            <FileUp :size="16" />立即拍卷上传
          </button>
        </section>

        <button
          v-if="topTarget"
          type="button"
          class="m-vermilion-focus"
          @click="openKpGraph(topTarget.kpCode, topTarget.kpName)"
        >
          <span class="red-stamp">朱砂根因</span>
          <span class="m-vf-copy">
            <strong>{{ topTarget.kpName }}</strong>
            <span class="num-tabular">掌握 {{ Math.round(topTarget.mastery * 100) }}% · 权重 {{ topTarget.examWeight.toFixed(2) }}</span>
          </span>
          <span class="m-vf-cta">溯源 <ArrowRight :size="12" /></span>
        </button>

        <section v-if="overview?.weakTopList?.length" class="m-card">
          <div class="m-card-head">
            <strong>优先突破薄弱考点</strong>
            <span class="m-card-sub">点击溯源先修链</span>
          </div>
          <div class="m-weak-list">
            <button
              v-for="w in overview.weakTopList.slice(0, 3)"
              :key="w.kpCode"
              type="button"
              class="m-weak-item"
              @click="openKpGraph(w.kpCode, w.kpName)"
            >
              <div class="m-weak-row">
                <div class="m-weak-copy">
                  <strong>{{ w.kpName }}</strong>
                  <span>{{ w.chapter }}</span>
                </div>
                <span class="m-weak-pct num-tabular">{{ Math.round(w.mastery * 100) }}%</span>
              </div>
              <div class="m-weak-bar">
                <span class="m-weak-fill" :style="{ width: `${Math.max(4, Math.min(100, Math.round(w.mastery * 100)))}%` }" />
              </div>
            </button>
          </div>
        </section>

        <section v-if="overview" class="m-card">
          <div class="m-card-head">
            <strong>今日行动清单</strong>
            <button type="button" class="m-link-btn" @click="sheetOpen = true">导出复习卷</button>
          </div>
          <div class="m-action-list">
            <button v-if="topTarget" type="button" class="m-action-row" @click="router.push('/review')">
              <span class="m-dot m-dot--red" />
              <span>优先攻克「{{ topTarget.kpName }}」错题变式</span>
              <ArrowRight :size="14" />
            </button>
            <button v-if="todayPlan" type="button" class="m-action-row" @click="router.push('/review')">
              <span class="m-dot" :class="todayPlanChecked ? 'm-dot--jade' : 'm-dot--cyan'" />
              <span>{{ todayPlan.focus || '完成今日 FSRS 间隔复习卡片' }}</span>
              <ArrowRight :size="14" />
            </button>
            <button type="button" class="m-action-row" @click="router.push('/knowledge')">
              <span class="m-dot m-dot--cyan" />
              <span>拍手写笔记或复盘错题原子卡入库</span>
              <ArrowRight :size="14" />
            </button>
          </div>
        </section>
      </div>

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
  </OpticalClickSpark>
</template>

<style scoped>
.render-hint__close:hover,
.page-container {
  position: relative;
}

.m-dash {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.m-hero-card {
  padding: 15px 14px;
  border-radius: 14px;
  background-color: rgba(16, 28, 44, 0.94);
  background-image:
    linear-gradient(to right, rgba(56, 189, 248, 0.035) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(56, 189, 248, 0.035) 1px, transparent 1px);
  background-size: 20px 20px;
  border: 1px solid rgba(56, 189, 248, 0.22);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.m-card,
.m-empty-card {
  padding: 13px 14px;
  border-radius: 14px;
  background: rgba(15, 25, 39, 0.86);
  border: 1px solid rgba(56, 86, 118, 0.4);
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.m-hero-top,
.m-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.m-eyebrow {
  font-size: 12px;
  font-weight: 600;
  color: #38bdf8;
}

.m-score-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.m-gauge-wrap {
  position: relative;
  width: 134px;
  height: 82px;
  flex-shrink: 0;
  display: flex;
  align-items: flex-end;
  justify-content: center;
}

.m-gauge-svg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

.m-gauge-readout {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding-bottom: 2px;
}

.m-score-val {
  font-size: 24px;
  font-weight: 700;
  line-height: 1;
  color: #38bdf8;
}

.m-score-val span {
  font-size: 12px;
  margin-left: 1px;
}

.m-gauge-caption {
  margin-top: 3px;
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.m-kpi-pills {
  flex: 1;
  min-width: 0;
  display: grid;
  grid-template-columns: 1fr;
  gap: 7px;
}

.m-kpi-pill {
  padding: 7px 10px;
  border-radius: 10px;
  background: rgba(12, 20, 32, 0.78);
  border: 1px solid rgba(56, 86, 118, 0.42);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.m-kpi-pill span {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.m-kpi-pill strong {
  font-size: 13px;
  color: var(--ink-primary);
}

.m-hero-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.m-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 44px;
  border-radius: 12px;
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
  border: 1px solid rgba(56, 189, 248, 0.25);
}

.m-btn--primary {
  background: linear-gradient(135deg, #2f94ea 0%, #1d64b8 100%);
  color: #ffffff;
  border-color: rgba(56, 189, 248, 0.4);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18);
}

.m-btn--ghost {
  background: rgba(15, 25, 38, 0.9);
  color: #e2e8f0;
}

.m-card-head strong {
  font-size: 13.5px;
  color: var(--ink-primary);
}

.m-card-sub {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.m-link-btn {
  border: none;
  background: transparent;
  color: #38bdf8;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.m-weak-list,
.m-action-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.m-vermilion-focus {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 11px 13px;
  border-radius: 12px;
  border: 1px solid rgba(244, 63, 94, 0.36);
  background: linear-gradient(135deg, rgba(244, 63, 94, 0.1) 0%, rgba(15, 25, 39, 0.9) 100%);
  text-align: left;
  cursor: pointer;
}

.m-vf-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.m-vf-copy strong {
  font-size: 13px;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.m-vf-copy span {
  font-size: 11px;
  color: var(--ink-muted);
}

.m-vf-cta {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  flex-shrink: 0;
  font-size: 12px;
  font-weight: 600;
  color: #fda4af;
}

.m-weak-item {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid rgba(56, 86, 118, 0.36);
  background: rgba(12, 20, 32, 0.72);
  text-align: left;
  cursor: pointer;
  color: var(--ink-primary);
}

.m-weak-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  width: 100%;
}

.m-weak-bar {
  width: 100%;
  height: 3px;
  border-radius: 99px;
  background: rgba(56, 86, 118, 0.32);
  overflow: hidden;
}

.m-weak-fill {
  display: block;
  height: 100%;
  border-radius: 99px;
  background: linear-gradient(90deg, #f43f5e 0%, #38bdf8 100%);
}

.m-action-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid rgba(56, 86, 118, 0.36);
  background: rgba(12, 20, 32, 0.72);
  text-align: left;
  cursor: pointer;
  color: var(--ink-primary);
}

.m-weak-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.m-weak-copy strong {
  font-size: 13px;
  color: var(--ink-primary);
}

.m-weak-copy span {
  font-size: 11px;
  color: var(--ink-subtle);
}

.m-weak-pct {
  font-size: 14px;
  font-weight: 700;
  color: #fda4af;
  flex-shrink: 0;
}

.m-action-row {
  justify-content: flex-start;
  font-size: 12.5px;
}

.m-action-row span:nth-child(2) {
  flex: 1;
}

.m-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}

.m-dot--red {
  background: #f43f5e;
}

.m-dot--cyan {
  background: #38bdf8;
}

.m-dot--jade {
  background: #2dd4bf;
}

.m-empty-card {
  text-align: center;
  align-items: center;
  padding: 24px 16px;
}

.m-empty-card p {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.m-share-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 9px;
  border-radius: 999px;
  border: 1px solid rgba(56, 189, 248, 0.3);
  background: rgba(56, 189, 248, 0.12);
  color: #7dd3fc;
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
}

@media (max-width: 380px) {
  .m-score-row {
    flex-direction: column;
    align-items: stretch;
  }
  .m-gauge-wrap {
    margin: 0 auto;
  }
  .m-hero-actions {
    grid-template-columns: 1fr;
  }
}

.calibration-sweep {
  position: fixed;
  inset: 0;
  pointer-events: none;
  z-index: 60;
  overflow: hidden;
}

.calibration-sweep::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  height: 3px;
  background: linear-gradient(90deg, transparent, #38bdf8 30%, #7dd3fc 50%, #38bdf8 70%, transparent);
  box-shadow: 0 0 18px rgba(56, 189, 248, 0.85), 0 0 42px rgba(56, 189, 248, 0.45);
  animation: sweepDown 0.5s cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

@keyframes sweepDown {
  0% {
    transform: translate3d(0, 0, 0);
    opacity: 0.95;
  }
  100% {
    transform: translate3d(0, 100vh, 0);
    opacity: 0;
  }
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

.page-container > :not(.tech-bg):not(.calibration-sweep) {
  position: relative;
  z-index: 1;
}

.header-left-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.head-btns {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.magnet-wrap {
  display: inline-flex;
  transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1);
}

.stage-switch {
  display: inline-flex;
  padding: 2px;
  border-radius: 6px;
  background: rgba(14, 23, 34, 0.85);
  border: 1px solid var(--border-hairline);
}

.stage-switch button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--ink-muted);
  font-size: 11.5px;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.stage-switch button.active {
  background: rgba(56, 189, 248, 0.2);
  color: #edf5fe;
  font-weight: 600;
}

/* ============ 首屏非对称主诊断仪 + 3D 倾角遥测堆叠 ============ */
.hero-console {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr);
  gap: 14px;
  margin-bottom: 14px;
}

.hero-instrument {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(220px, 0.95fr);
  gap: 16px;
  padding: 15px 17px;
  background: linear-gradient(155deg, rgba(28, 42, 60, 0.96) 0%, rgba(20, 31, 45, 0.96) 100%);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
  box-shadow: var(--shadow-card);
}

.instrument-left {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
  min-width: 0;
}

.inst-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.inst-delta {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  color: #2dd4bf;
  padding: 1px 7px;
  border-radius: 4px;
  background: rgba(45, 212, 191, 0.12);
  border: 1px solid rgba(45, 212, 191, 0.3);
}

.inst-delta.down {
  color: #fda4af;
  background: rgba(244, 63, 94, 0.12);
  border-color: rgba(244, 63, 94, 0.35);
}

.inst-score-row {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
}

.inst-val {
  font-size: 38px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.03em;
  color: #5faee3;
}

.inst-val--cyan {
  color: #38bdf8;
}

.inst-val--amber {
  color: #f5b731;
}

.inst-val--vermilion {
  color: #fda4af;
}

.inst-val span {
  font-size: 15px;
  font-weight: 500;
  color: var(--ink-muted);
  margin-left: 3px;
}

/* 交互游标刻度尺 */
.vernier-box {
  padding: 9px 11px;
  border-radius: 6px;
  background: rgba(14, 23, 34, 0.72);
  border: 1px solid rgba(56, 189, 248, 0.16);
}

.vernier-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11.5px;
  color: var(--ink-muted);
  margin-bottom: 7px;
}

.vernier-targets {
  display: inline-flex;
  gap: 4px;
}

.vernier-targets button {
  padding: 2px 7px;
  border-radius: 4px;
  border: 1px solid var(--border-hairline);
  background: transparent;
  color: var(--ink-muted);
  font-size: 11.5px;
  font-family: var(--font-mono);
  cursor: pointer;
  transition: all 0.14s ease;
}

.vernier-targets button.active {
  background: rgba(56, 189, 248, 0.2);
  border-color: rgba(56, 189, 248, 0.55);
  color: #edf5fe;
}

.vernier-track {
  position: relative;
  height: 6px;
  border-radius: 99px;
  background: #101925;
  border: 1px solid rgba(56, 189, 248, 0.14);
}

.vernier-fill {
  height: 100%;
  border-radius: 99px;
  background: linear-gradient(90deg, #f43f5e 0%, #f5b731 55%, #38bdf8 82%, #2dd4bf 100%);
  transition: width 0.65s cubic-bezier(0.22, 1, 0.36, 1);
}

.vernier-target-pin {
  position: absolute;
  top: -3px;
  bottom: -3px;
  width: 1.5px;
  background: rgba(255, 255, 255, 0.52);
  transition: left 0.3s ease;
}

.vernier-needle {
  position: absolute;
  top: -4px;
  width: 4px;
  height: 12px;
  margin-left: -2px;
  border-radius: 2px;
  background: #edf5fe;
  box-shadow: 0 0 8px rgba(56, 189, 248, 0.9);
  transition: left 0.65s cubic-bezier(0.22, 1, 0.36, 1);
}

.vernier-scale {
  display: flex;
  justify-content: space-between;
  margin-top: 5px;
  font-family: var(--font-mono);
  font-size: 9.5px;
  color: var(--ink-subtle);
}

.vernier-scale span.active {
  color: #7dd3fc;
  font-weight: 600;
}

.vernier-status {
  margin-top: 4px;
  font-size: 11px;
  color: var(--ink-muted);
}

.vernier-status strong.up {
  color: #2dd4bf;
}

.vernier-status strong.down {
  color: #fda4af;
}

/* 朱砂批阅靶点卡 */
.vermilion-focus {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 8px 10px;
  border-radius: 6px;
  border: 1px solid rgba(244, 63, 94, 0.34);
  background: linear-gradient(90deg, rgba(244, 63, 94, 0.11) 0%, rgba(20, 30, 43, 0.72) 100%);
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: border-color 0.16s ease, transform 0.16s ease;
}

.vermilion-focus:hover {
  border-color: rgba(244, 63, 94, 0.66);
  transform: translateX(2px);
}

.vermilion-focus--calm {
  cursor: default;
  border-color: var(--border-hairline);
  background: rgba(16, 26, 38, 0.55);
}

.vermilion-focus--calm:hover {
  transform: none;
  border-color: var(--border-hairline);
}

.vf-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.vf-copy strong {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.vf-copy span {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.vf-cta {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: 11.5px;
  font-weight: 600;
  color: #fda4af;
  flex-shrink: 0;
}

.instrument-core {
  min-height: 224px;
}

/* 右侧 3 张遥测堆叠卡 */
.telemetry-stack {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tele-tilt {
  flex: 1;
  display: flex;
  transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}

.tele-card {
  width: 100%;
  padding: 11px 14px;
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
  background: linear-gradient(180deg, rgba(30, 44, 62, 0.94) 0%, rgba(23, 35, 50, 0.96) 100%);
}

.tele-card :deep(.relative.z-10) {
  width: 100%;
}

.tele-card--clickable {
  cursor: pointer;
}

.tele-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.telemetry-tag--vermilion {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: #fda4af;
}

.beacon-pulse {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #f43f5e;
  box-shadow: 0 0 8px #f43f5e;
  animation: beaconGlow 2s ease-in-out infinite;
}

@keyframes beaconGlow {
  0%, 100% {
    opacity: 1;
    transform: scale(1);
  }
  50% {
    opacity: 0.45;
    transform: scale(1.35);
  }
}

.tele-chip {
  font-family: var(--font-mono);
  font-size: 9.5px;
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px solid var(--border-hairline);
  color: var(--ink-muted);
  background: rgba(14, 23, 34, 0.72);
}

.tele-chip--teal {
  color: #5eead4;
  border-color: rgba(45, 212, 191, 0.32);
}

.tele-arrow {
  color: #fda4af;
}

.tele-main {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin: 4px 0 2px;
}

.tele-val {
  font-size: 22px;
  font-weight: 700;
  line-height: 1.15;
  color: var(--ink-primary);
}

.tele-val span {
  font-size: 11.5px;
  font-weight: 500;
  color: var(--ink-muted);
  margin-left: 2px;
}

.tele-val--teal {
  color: #2dd4bf;
}

.tele-val--coral {
  color: #fda4af;
}

.kpi-slash {
  font-style: normal;
  font-size: 14px;
  font-weight: 400;
  color: var(--ink-subtle);
  margin: 0 4px;
}

.tele-sub {
  font-size: 11px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* ============ Bento 网格 ============ */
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
  margin: 2px 0 0;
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

.orbit-stage {
  min-height: 292px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.chapter-focus-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  padding: 6px 10px;
  border-radius: 6px;
  background: rgba(14, 23, 34, 0.78);
  border: 1px solid rgba(56, 189, 248, 0.25);
  font-size: 12px;
  color: var(--ink-primary);
}

.chapter-focus-bar strong {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.focus-clear {
  border: none;
  background: transparent;
  color: var(--ink-muted);
  cursor: pointer;
  display: inline-flex;
  padding: 2px;
}

.focus-clear:hover {
  color: var(--ink-primary);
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
  color: #fda4af;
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
  gap: 8px;
  width: 100%;
  padding: 8px 10px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: rgba(16, 26, 38, 0.55);
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: border-color 0.15s ease, background-color 0.15s ease, transform 0.15s ease;
}

.action-row:hover {
  border-color: rgba(75, 163, 227, 0.48);
  background: rgba(75, 163, 227, 0.08);
  transform: translateX(2px);
}

.action-code {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-subtle);
  flex-shrink: 0;
}

.action-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
}

.action-dot--coral {
  background: #f43f5e;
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
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.action-arrow {
  color: var(--ink-subtle);
  flex-shrink: 0;
}

/* 细环图 + 右侧联动图例 */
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
  font-size: 11.5px;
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
  gap: 5px;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  padding: 2px 6px;
  border-radius: 4px;
  transition: background-color 0.14s ease;
}

.legend-item:hover {
  background: rgba(56, 189, 248, 0.1);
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

.deep-title-wrap {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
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
  transition: background-color 0.14s ease, border-color 0.14s ease, transform 0.14s ease;
}

.prediction-list li:hover,
.prediction-list li.active {
  background: rgba(75, 163, 227, 0.12);
  border-color: rgba(75, 163, 227, 0.42);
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
  color: #2dd4bf;
}

.whatif-projection {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin: 8px 0 8px;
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
  color: #38bdf8;
}

.whatif-note {
  font-size: 11px;
  color: var(--ink-muted);
}

.whatif-gauge {
  position: relative;
  height: 7px;
  border-radius: 99px;
  background: #111b27;
  overflow: hidden;
  margin-bottom: 11px;
}

.whatif-gauge__proj,
.whatif-gauge__now {
  position: absolute;
  top: 0;
  left: 0;
  bottom: 0;
  border-radius: 99px;
  transition: width 0.55s cubic-bezier(0.16, 1, 0.3, 1);
}

.whatif-gauge__proj {
  background: linear-gradient(90deg, rgba(45, 212, 191, 0.45), rgba(56, 189, 248, 0.72));
}

.whatif-gauge__now {
  background: #f43f5e;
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
  color: #2dd4bf;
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

/* ============ 3D 剧场内部排版 ============ */
.deck-shell {
  margin-top: 4px;
}

.deck-grid-hero {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(260px, 1.05fr);
  gap: 18px;
  align-items: stretch;
}

.deck-col-main {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.deck-core-box {
  min-height: 360px;
}

.deck-metrics-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.dm-pill {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 8px 10px;
  border-radius: 6px;
  background: rgba(14, 23, 34, 0.72);
  border: 1px solid var(--border-hairline);
}

.dm-pill span {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.dm-pill strong {
  font-size: 16px;
  color: var(--ink-primary);
}

.dm-pill--red {
  border-color: rgba(244, 63, 94, 0.35);
}

.dm-pill--red strong {
  color: #fda4af;
}

.deck-grid-two {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}

.deck-subcard {
  padding: 10px 12px;
  border-radius: 7px;
  background: rgba(14, 23, 34, 0.6);
  border: 1px solid var(--border-hairline);
}

.deck-growth-wrap {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

/* ============ 翻页 & 视图翻转过渡 ============ */
.view-flip-enter-active,
.view-flip-leave-active {
  transition: opacity 0.22s ease, transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}

.view-flip-enter-from {
  opacity: 0;
  transform: perspective(900px) rotateX(8deg) scale(0.97);
}

.view-flip-leave-to {
  opacity: 0;
  transform: perspective(900px) rotateX(-8deg) scale(0.97);
}

.slide-next-enter-active,
.slide-next-leave-active,
.slide-prev-enter-active,
.slide-prev-leave-active {
  transition: opacity 0.2s ease, transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}

.slide-next-enter-from {
  opacity: 0;
  transform: translateX(18px);
}

.slide-next-leave-to {
  opacity: 0;
  transform: translateX(-18px);
}

.slide-prev-enter-from {
  opacity: 0;
  transform: translateX(-18px);
}

.slide-prev-leave-to {
  opacity: 0;
  transform: translateX(18px);
}

.tip-fade-enter-active,
.tip-fade-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}

.tip-fade-enter-from,
.tip-fade-leave-to {
  opacity: 0;
  transform: translateY(4px);
}

@media (max-width: 1120px) {
  .hero-console {
    grid-template-columns: 1fr;
  }
  .telemetry-stack {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .hero-instrument,
  .bento-row,
  .prediction-grid,
  .deck-grid-hero,
  .deck-grid-two {
    grid-template-columns: 1fr;
  }
  .deep-title-wrap {
    width: 100%;
    min-width: 0;
  }
  .deep-title-wrap :deep(.glass-tabs) {
    max-width: 100%;
    min-width: 0;
  }
  .telemetry-stack {
    grid-template-columns: 1fr;
  }
  .whatif-panel {
    border-left: none;
    padding-left: 0;
    border-top: 1px solid var(--border-hairline);
    padding-top: 14px;
  }
  .deck-core-box {
    min-height: 260px;
  }
}
</style>
