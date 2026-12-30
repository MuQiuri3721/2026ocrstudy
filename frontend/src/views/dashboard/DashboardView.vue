<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { TransitionPresets, useTransition } from '@vueuse/core'
import { toast } from 'vue-sonner'
import echarts, { type EChartsType } from '@/utils/echarts'
import { ArrowRight, Box, Clock3, FileText, FileUp, GitBranch, LayoutGrid, Maximize2, Share2, X } from 'lucide-vue-next'
import { api } from '@/api/client'
import { createScopedRequest } from '@/utils/scopedRequest'
import LoadErrorState from '@/components/LoadErrorState.vue'
import { useLoadError } from '@/composables/useLoadError'
import { shareStudySummary, triggerHaptic } from '@/utils/deviceCapabilities'
import { formatDayLabel } from '@/utils/displayLabels'
import { escapeHtml } from '@/utils/mathRender'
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
import { useMagnetic, useScramble } from '@/composables/useMotion'
import AnimatedNumber from '@/components/AnimatedNumber.vue'
import ActivityRings, { type ActivityRingItem } from '@/components/board/ActivityRings.vue'
import BlueprintCore3D, { type BlueprintNode } from '@/components/board/BlueprintCore3D.vue'
import BlueprintStageDeck, { type StageSlide } from '@/components/board/BlueprintStageDeck.vue'
import BoardBarList, { type BoardBarItem } from '@/components/board/BoardBarList.vue'
import OrbitRing, { type OrbitItem } from '@/components/design/OrbitRing.vue'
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

const mainStageTab = ref<'chapters' | 'trend' | 'growth'>('chapters')
const inspectedKp = ref<{
  kpCode: string
  kpName: string
  chapter: string
  mastery: number
  examWeight: number
} | null>(null)
const inspectorGraph = ref<PrereqGraphData | null>(null)
const inspectorGraphLoading = ref(false)
const inspectorWhatIf = ref<WhatIfResult | null>(null)
const inspectorWhatIfLoading = ref(false)
const kpInspectorRef = ref<HTMLElement | null>(null)

const trendViewMode = ref<'envelope' | 'topics'>('envelope')
const hoveredExamIdx = ref<number | null>(null)

const rawTitle = computed(() =>
  subjectStore.activePack ? `${subjectStore.activePack.name}学情诊断台` : '全学段多学科学情诊断台'
)
const decodedTitle = useScramble(() => rawTitle.value, 620)

const uploadMagnetRef = ref<HTMLElement | null>(null)
useMagnetic(() => uploadMagnetRef.value, 0.16)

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

const predictionRequest = createScopedRequest(() => subjectStore.activeSubject)

function loadPrediction(): Promise<void> {
  return predictionRequest.run(async (subject, isCurrent) => {
    try {
      const next = await api.getPrediction(subject)
      if (isCurrent()) prediction.value = next
    } catch {
      if (isCurrent()) prediction.value = null
    }
  })
}

async function selectPrediction(item: KpPredictionItem) {
  if (whatIfCode.value === item.kpCode) {
    whatIfCode.value = ''
    whatIf.value = null
    return
  }
  const targetCode = item.kpCode
  whatIfCode.value = targetCode
  whatIf.value = null
  whatIfLoading.value = true
  try {
    const next = await api.getWhatIf(targetCode)
    if (whatIfCode.value === targetCode) {
      whatIf.value = next
    }
  } catch {
    if (whatIfCode.value === targetCode) {
      whatIf.value = null
    }
  } finally {
    if (whatIfCode.value === targetCode) {
      whatIfLoading.value = false
    }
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
const animatedMasterySource = ref(0)
const animatedMastery = useTransition(animatedMasterySource, {
  duration: 720,
  transition: TransitionPresets.easeOutCubic
})
watch(
  masteryPct,
  (val) => {
    animatedMasterySource.value = Number.isFinite(val) ? val : 0
  },
  { immediate: true }
)
const heroMasteryParts = computed(() => {
  const fixed = Math.max(0, animatedMastery.value).toFixed(1)
  const dotIdx = fixed.indexOf('.')
  return {
    intPart: dotIdx >= 0 ? fixed.slice(0, dotIdx) : fixed,
    decPart: dotIdx >= 0 ? fixed.slice(dotIdx) : '.0'
  }
})

function onCardPointerMove(e: MouseEvent) {
  const el = e.currentTarget as HTMLElement | null
  if (!el) return
  const rect = el.getBoundingClientRect()
  el.style.setProperty('--mx', `${e.clientX - rect.left}px`)
  el.style.setProperty('--my', `${e.clientY - rect.top}px`)
}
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

const filteredWeakList = computed(() => {
  const all = overview.value?.weakTopList ?? []
  const chap = focusedChapter.value?.chapter
  if (!chap) return all
  return all.filter((w) => w.chapter === chap)
})

const inspectedPrediction = computed(() => {
  const code = inspectedKp.value?.kpCode
  if (!code) return null
  return prediction.value?.items?.find((item) => item.kpCode === code) ?? null
})

const inspectorPrereqNodes = computed(() => {
  const nodes = inspectorGraph.value?.nodes ?? []
  return [...nodes].sort((a, b) => b.depth - a.depth)
})

async function selectInspectorKp(
  kp: {
    kpCode: string
    kpName: string
    chapter?: string
    mastery?: number
    examWeight?: number
  },
  scrollToPanel = false
) {
  const targetCode = kp.kpCode
  const fallbackWeak = overview.value?.weakTopList?.find((w) => w.kpCode === targetCode)
  inspectedKp.value = {
    kpCode: targetCode,
    kpName: kp.kpName,
    chapter: kp.chapter ?? fallbackWeak?.chapter ?? '',
    mastery: kp.mastery ?? fallbackWeak?.mastery ?? 0,
    examWeight: kp.examWeight ?? fallbackWeak?.examWeight ?? 0
  }
  if (scrollToPanel) {
    void nextTick(() => {
      kpInspectorRef.value?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    })
  }
  inspectorGraph.value = null
  inspectorWhatIf.value = null
  inspectorGraphLoading.value = true
  inspectorWhatIfLoading.value = true

  const graphPromise = api
    .getKpPrerequisites(targetCode)
    .then((res) => {
      if (inspectedKp.value?.kpCode === targetCode) inspectorGraph.value = res
    })
    .catch(() => {
      if (inspectedKp.value?.kpCode === targetCode) inspectorGraph.value = null
    })
    .finally(() => {
      if (inspectedKp.value?.kpCode === targetCode) inspectorGraphLoading.value = false
    })

  const whatIfPromise = api
    .getWhatIf(targetCode)
    .then((res) => {
      if (inspectedKp.value?.kpCode === targetCode) inspectorWhatIf.value = res
    })
    .catch(() => {
      if (inspectedKp.value?.kpCode === targetCode) inspectorWhatIf.value = null
    })
    .finally(() => {
      if (inspectedKp.value?.kpCode === targetCode) inspectorWhatIfLoading.value = false
    })

  await Promise.all([graphPromise, whatIfPromise])
}

function onCoreNodeSelect(node: BlueprintNode) {
  if (node.kind === 'weak') {
    if (stageMode.value === 'deck') {
      void openKpGraph(node.id, node.label)
      return
    }
    void selectInspectorKp(
      {
        kpCode: node.id,
        kpName: node.label,
        chapter: node.sub || '',
        mastery: node.value / 100
      },
      true
    )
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
  const isEmptySubject = archivedTasks.value === 0 && archivedQuestions.value === 0 && due === 0
  const reviewClear = isEmptySubject ? 0 : Math.max(18, Math.min(100, Math.round(100 - due * 9)))
  return [
    {
      label: '综合掌握度',
      value: overview.value.overallMastery * 100,
      color: '#4BA3E3',
      sub: isEmptySubject ? '上传首份试卷后生成' : '跨章节加权掌握度'
    },
    {
      label: '校对闭环率',
      value: reviewedRatePct.value,
      color: '#3DA599',
      sub: isEmptySubject ? '暂无待校对题目' : '低置信 OCR 人工校对'
    },
    {
      label: '今日复习达成',
      value: reviewClear,
      color: '#D4A24C',
      sub: isEmptySubject ? '暂无待复习记录' : due > 0 ? `剩余 ${due} 题待清空` : '今日 FSRS 已清空'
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
  activeGraph.value = null
  graphDialogOpen.value = true
  graphLoading.value = true
  try {
    activeGraph.value = await api.getKpPrerequisites(kpCode)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '先修图谱加载失败')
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
    const kpFreq = new Map<string, number>()
    for (const p of pts) {
      for (const k of Object.keys(p.series || {})) {
        kpFreq.set(k, (kpFreq.get(k) || 0) + 1)
      }
    }
    const seriesNames = Array.from(kpFreq.entries())
      .sort((a, b) => b[1] - a[1])
      .slice(0, 4)
      .map(([k]) => k)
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
          const title = escapeHtml((visible[0].axisValueLabel || '').replace('\n', ' · '))
          const rows = visible
            .map((p) => {
              const raw = Array.isArray(p.value) ? p.value[1] : p.value
              return `<div style="display:flex;align-items:center;justify-content:space-between;gap:14px;margin-top:3px">
                <span style="display:inline-flex;align-items:center;gap:6px;color:#9DB4CC"><i style="width:7px;height:7px;border-radius:50%;background:${escapeHtml(String(p.color || ''))};display:inline-block"></i>${escapeHtml(p.seriesName)}</span>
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
        ...(isEnvelope && seriesNames.length > 0
          ? [
              {
                name: seriesNames[0],
                type: 'line',
                smooth: 0.32,
                showSymbol: false,
                lineStyle: { width: 1.3, color: CHART_PALETTE.ochre, type: 'dashed', opacity: 0.85 },
                itemStyle: { color: CHART_PALETTE.ochre },
                data: pts.map((p) => p.series[seriesNames[0]])
              }
            ]
          : isEnvelope
            ? []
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

const dashboardRequest = createScopedRequest(() => subjectStore.activeSubject)

/* 看板接口挂了时概览/趋势/热力图全空，若不区分就会被读成「今天还没学习」 */
const { error: loadError, capture: captureLoadError, clear: clearLoadError } = useLoadError('加载学情看板失败')

function loadDashboard(): Promise<void> {
  return dashboardRequest.run(async (sub, isCurrent) => {
    loading.value = true
    profile.value = null
    focusedChapter.value = null
    clearLoadError()
    try {
      const [ov, tr, hm] = await Promise.all([
        api.getMasteryOverview(sub),
        api.getMasteryTrend(sub),
        api.getStudyHeatmap(7, sub).catch(() => null)
      ])
      if (!isCurrent()) return
      overview.value = ov
      trend.value = tr
      todayEvents.value = pickTodayCell(hm?.cells)
      if (subjectStore.activeSubject === sub) {
        if (ov?.weakTopList?.length) {
          void selectInspectorKp(ov.weakTopList[0])
        } else {
          inspectedKp.value = null
          inspectorGraph.value = null
          inspectorWhatIf.value = null
        }
      }
      void api
        .getLearnerProfile(sub)
        .then((prof) => {
          if (isCurrent()) profile.value = prof
        })
        .catch(() => null)
    } catch (err) {
      if (!isCurrent()) return
      captureLoadError(err, '加载学情看板失败')
      toast.error(err instanceof Error ? err.message : '加载学情看板失败')
    } finally {
      if (isCurrent()) {
        loading.value = false
        await nextTick()
        if (isCurrent()) renderCharts()
      }
    }
  })
}

const viewActive = ref(true)
let dirtyOnActivate = false

watch(
  () => subjectStore.activeSubject,
  () => {
    overview.value = null
    trend.value = []
    prediction.value = null
    whatIf.value = null
    whatIfCode.value = ''
    inspectedKp.value = null
    inspectorGraph.value = null
    inspectorWhatIf.value = null
    triggerCalibrationSweep()
    if (!viewActive.value) {
      dirtyOnActivate = true
      return
    }
    void loadDashboard()
    void loadPrediction()
  }
)

watch([mainStageTab], async () => {
  await nextTick()
  renderCharts()
  handleResize()
})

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
  dashboardRequest.invalidate()
  predictionRequest.invalidate()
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

      <!-- 桌面端工作台：扁平顶栏 + 四列指标带 + 双栏 Master-Detail 与联动 Inspector -->
      <template v-if="!isMobile">
        <header class="ws-header">
          <div class="ws-header__left">
            <h1 class="ws-title">{{ decodedTitle }}</h1>
            <p class="ws-meta num-tabular">
              {{ subjectStore.activeLabel }} · {{ todayLabel }} · 今日记录 {{ todayEvents }} 次学习事件
            </p>
          </div>
          <div class="head-btns">
            <div class="stage-switch" role="group" aria-label="看板视图模式">
              <button
                type="button"
                :class="{ active: stageMode === 'bento' }"
                @click="stageMode = 'bento'"
              >
                <LayoutGrid :size="12" />工作台
              </button>
              <button
                type="button"
                :class="{ active: stageMode === 'deck' }"
                @click="stageMode = 'deck'"
              >
                <Box :size="12" />3D 总览
              </button>
            </div>

            <el-button size="small" @click="sheetOpen = true">
              <FileText :size="13" style="margin-right: 5px" />复习卷 / Anki
            </el-button>
            <span ref="uploadMagnetRef" class="magnet-wrap">
              <el-button size="small" type="primary" @click="router.push('/upload')">
                <FileUp :size="13" style="margin-right: 5px" />上传新试卷
              </el-button>
            </span>
          </div>
        </header>

        <!-- ======================== 模式 A：Editorial Bento 错落展板 + 联动工作台 ======================== -->
        <template v-if="overview && stageMode === 'bento'">
          <!-- 顶部 12 列非对称展板拼盘（Apple Keynote + 精密仪器排印） -->
          <section class="bento-mosaic" aria-label="学情主展板">
            <!-- 7×2 C 位主视觉：超大拆分艺术数字 + 嵌入式无界 3D 星核 -->
            <div class="bm-card bm-hero" style="--reveal-i: 0" @mousemove="onCardPointerMove">
              <div class="bm-hero__copy">
                <div class="bm-hero__top">
                  <span class="bm-kicker">综合学情诊断</span>
                  <span
                    v-if="masteryDelta !== null"
                    class="ws-kpi__delta num-tabular"
                    :class="{ down: masteryDelta < 0 }"
                  >
                    {{ masteryDelta >= 0 ? '▲ +' : '▼ ' }}{{ masteryDelta.toFixed(1) }}%
                  </span>
                  <div class="ws-bench-switch">
                    <button
                      type="button"
                      :class="{ active: vernierTarget === 60 }"
                      @click="vernierTarget = 60"
                    >
                      60%
                    </button>
                    <button
                      type="button"
                      :class="{ active: vernierTarget === 80 }"
                      @click="vernierTarget = 80"
                    >
                      80%
                    </button>
                  </div>
                </div>

                <div class="bm-display-num num-tabular">
                  <span class="bm-num-int" :class="`inst-val--${masteryTone}`">{{ heroMasteryParts.intPart }}</span>
                  <span class="bm-num-dec">{{ heroMasteryParts.decPart }}<small>%</small></span>
                </div>

                <div class="bm-hero__bench">
                  <p class="bm-diagnosis num-tabular">
                    <template v-if="vernierDelta >= 0">
                      已越过 {{ vernierTarget }}% 基准线 <em class="up">+{{ vernierDelta.toFixed(1) }}%</em>
                    </template>
                    <template v-else>
                      距 {{ vernierTarget }}% 优良线尚差 <em class="down">{{ Math.abs(vernierDelta).toFixed(1) }}%</em>
                    </template>
                  </p>
                  <div class="ws-bench-bar" aria-hidden="true">
                    <div
                      class="ws-bench-bar__fill"
                      :class="`is-${masteryTone}`"
                      :style="{ width: `${Math.min(100, Math.max(2, masteryPct))}%` }"
                    />
                    <span class="ws-bench-bar__tick" :style="{ left: `${vernierTarget}%` }" />
                  </div>
                </div>

                <button
                  v-if="topTarget"
                  type="button"
                  class="bm-root-pill"
                  data-spark="vermilion"
                  @click="selectInspectorKp(topTarget, true)"
                >
                  <span class="bm-root-dot" aria-hidden="true" />
                  <span class="bm-root-text">
                    <b>首要根因</b>
                    <strong>{{ topTarget.kpName }}</strong>
                    <em class="num-tabular">{{ Math.round(topTarget.mastery * 100) }}%</em>
                  </span>
                  <ArrowRight :size="13" class="bm-root-arrow" />
                </button>
                <div v-else-if="archivedTasks === 0 && archivedQuestions === 0" class="bm-root-pill bm-root-pill--calm">
                  <span class="bm-root-text">
                    <b>暂无测试记录</b>
                    <strong>上传首份试卷后开启智能诊断与归因</strong>
                  </span>
                </div>
                <div v-else class="bm-root-pill bm-root-pill--calm">
                  <span class="bm-root-text">
                    <b>状态良好</b>
                    <strong>当前学科暂无红色薄弱靶点</strong>
                  </span>
                </div>
              </div>

              <div class="bm-hero__art">
                <BlueprintCore3D
                  :mastery="masteryPct"
                  :nodes="coreNodes"
                  :active="viewActive && stageMode === 'bento'"
                  :borderless="true"
                  @select="onCoreNodeSelect"
                />
              </div>
            </div>

            <!-- 宣言砖（5列×1行）：待复习>0 为朱砂陶瓷，清零时切换为翡翠青瓷 -->
            <button
              type="button"
              class="bm-card bm-tile-review"
              :class="{ 'is-clear': overview.dueReviewCount === 0 }"
              style="--reveal-i: 1"
              :data-spark="overview.dueReviewCount > 0 ? 'vermilion' : undefined"
              @mousemove="onCardPointerMove"
              @click="router.push('/review')"
            >
              <div class="bm-review-left">
                <span class="bm-kicker is-on-crimson">
                  <span class="beacon-pulse beacon-pulse--white" aria-hidden="true" />
                  FSRS 待复习
                </span>
                <div class="bm-big-stat num-tabular">
                  <AnimatedNumber :value="overview.dueReviewCount" />
                  <span class="bm-unit is-on-crimson">题</span>
                </div>
              </div>
              <div class="bm-review-right">
                <span class="bm-review-cta">
                  立即进入 <ArrowRight :size="14" />
                </span>
                <svg class="bm-pulse-svg" viewBox="0 0 180 42" fill="none" aria-hidden="true">
                  <path
                    d="M4 36 C32 36, 44 8, 72 13 C96 17, 108 33, 134 20 C150 12, 162 8, 176 5"
                    stroke="rgba(255, 255, 255, 0.78)"
                    stroke-width="2.2"
                    stroke-linecap="round"
                  />
                  <path
                    d="M4 36 C32 36, 44 8, 72 13 C96 17, 108 33, 134 20 C150 12, 162 8, 176 5 L176 42 L4 42 Z"
                    fill="rgba(255, 255, 255, 0.12)"
                  />
                  <circle cx="176" cy="5" r="3.4" fill="#ffffff" />
                </svg>
                <span class="bm-tile-sub is-on-crimson">
                  {{ overview.dueReviewCount > 0 ? '按遗忘曲线优先级排序' : '今日队列已清空 · 可做变式巩固' }}
                </span>
              </div>
            </button>

            <!-- 哑光黑曜石精密砖（2列×1行）：归档档案 + 校对闭环 -->
            <div class="bm-card bm-tile-archive" style="--reveal-i: 2" @mousemove="onCardPointerMove">
              <div class="bm-arch-top">
                <span class="bm-kicker">归档档案</span>
                <strong class="bm-arch-val num-tabular">
                  <AnimatedNumber :value="archivedTasks" /><span class="ws-kpi__unit">卷</span>
                  <em class="kpi-slash">/</em>
                  <AnimatedNumber :value="archivedQuestions" /><span class="ws-kpi__unit">题</span>
                </strong>
                <span class="bm-tile-sub">
                  {{
                    subjectStore.activePack
                      ? `${subjectStore.activePack.kpCount} 考点加权`
                      : `${subjectStore.packs.reduce((s, p) => s + p.kpCount, 0).toLocaleString()} 多学科考点`
                  }}
                </span>
              </div>
              <div class="bm-arch-bottom num-tabular">
                <div class="bm-arch-meta">
                  <span>校对闭环</span>
                  <b class="is-teal">{{ reviewedRatePct }}%</b>
                </div>
                <div class="bm-arch-bar" aria-hidden="true">
                  <i :style="{ width: `${Math.min(100, Math.max(2, reviewedRatePct))}%` }" />
                </div>
              </div>
            </div>

            <!-- 磨砂行动轨（3列×1行）：今日优先行动 -->
            <div class="bm-card bm-actions" style="--reveal-i: 3" @mousemove="onCardPointerMove">
              <div class="bm-card__head">
                <span class="bm-kicker">今日优先行动</span>
                <span class="panel-meta">{{ todayPlan ? formatDayLabel(todayPlan.day) : '推荐' }}</span>
              </div>

              <div class="bm-act-list">
                <button type="button" class="bm-act-row" data-spark="vermilion" @click="router.push('/review')">
                  <span class="bm-act-idx num-tabular is-coral">01</span>
                  <span class="bm-act-copy">
                    <strong>{{ overview.dueReviewCount > 0 ? `清空 ${overview.dueReviewCount} 道待复习` : '今日复习已清空' }}</strong>
                    <span>{{ overview.dueReviewCount > 0 ? '约 10 分钟一轮' : '可做变式巩固' }}</span>
                  </span>
                  <ArrowRight :size="12" class="bm-act-arrow" />
                </button>

                <button v-if="topTarget" type="button" class="bm-act-row" @click="selectInspectorKp(topTarget, true)">
                  <span class="bm-act-idx num-tabular is-blue">02</span>
                  <span class="bm-act-copy">
                    <strong>攻克「{{ topTarget.kpName }}」</strong>
                    <span>掌握 {{ Math.round(topTarget.mastery * 100) }}% · 先修溯源</span>
                  </span>
                  <ArrowRight :size="12" class="bm-act-arrow" />
                </button>

                <button v-if="todayPlan" type="button" class="bm-act-row" @click="router.push('/profile')">
                  <span class="bm-act-idx num-tabular is-teal">03</span>
                  <span class="bm-act-copy">
                    <strong>{{ todayPlan.focus }}</strong>
                    <span>{{ todayPlanChecked ? '今日已打卡' : `${todayPlan.estMinutes} 分钟` }}</span>
                  </span>
                  <ArrowRight :size="12" class="bm-act-arrow" />
                </button>
              </div>
            </div>
          </section>

          <!-- 行 2：7:5 等高图表层（左：主舞台图表；右：错题成因 + 预测校准 / 学情闭环摘要） -->
          <section class="ws-row ws-row--charts">
            <div class="ws-panel ws-stage">
                <div class="ws-stage__head">
                  <div class="ws-tabs" role="tablist" aria-label="主诊断视图">
                    <button
                      type="button"
                      role="tab"
                      :aria-selected="mainStageTab === 'chapters'"
                      :class="{ active: mainStageTab === 'chapters' }"
                      @click="mainStageTab = 'chapters'"
                    >
                      章节分布
                    </button>
                    <button
                      type="button"
                      role="tab"
                      :aria-selected="mainStageTab === 'trend'"
                      :class="{ active: mainStageTab === 'trend' }"
                      @click="mainStageTab = 'trend'"
                    >
                      跨次演进
                    </button>
                    <button
                      type="button"
                      role="tab"
                      :aria-selected="mainStageTab === 'growth'"
                      :class="{ active: mainStageTab === 'growth' }"
                      @click="mainStageTab = 'growth'"
                    >
                      成长与对比
                    </button>
                  </div>

                  <div v-if="mainStageTab === 'chapters'" class="mini-seg">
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

                  <div v-else-if="mainStageTab === 'trend'" class="ws-stage__right">
                    <div v-if="activeExamHud" class="ws-hud num-tabular">
                      <span>{{ activeExamHud.label }}</span>
                      <strong>{{ activeExamHud.overall }}%</strong>
                      <span
                        v-if="activeExamHud.delta !== null"
                        :class="activeExamHud.delta >= 0 ? 'hud-up' : 'hud-down'"
                      >
                        {{ activeExamHud.delta >= 0 ? '+' : '' }}{{ activeExamHud.delta.toFixed(1) }}%
                      </span>
                    </div>
                    <div class="mini-seg">
                      <button
                        type="button"
                        :class="{ active: trendViewMode === 'envelope' }"
                        @click="trendViewMode = 'envelope'"
                      >
                        区间包络
                      </button>
                      <button
                        type="button"
                        :class="{ active: trendViewMode === 'topics' }"
                        @click="trendViewMode = 'topics'"
                      >
                        专题拆解
                      </button>
                    </div>
                  </div>
                </div>

                <div class="ws-stage__body">
                  <template v-if="mainStageTab === 'chapters'">
                    <Transition name="view-flip" mode="out-in" @after-enter="onChapterViewEntered">
                      <div v-if="chapterViewMode === 'bar'" key="bar" class="chart-wrap">
                        <div ref="barRef" class="ws-chart-stage" />
                        <p v-if="!overview.chapterDistribution?.length" class="chart-empty">
                          当前学科暂无章节数据，上传并解析一份试卷后自动生成
                        </p>
                      </div>
                      <div v-else key="orbit" class="ws-orbit-stage">
                        <OrbitRing
                          v-if="orbitChapterItems.length"
                          :items="orbitChapterItems"
                          :active="viewActive && stageMode === 'bento' && mainStageTab === 'chapters' && chapterViewMode === 'orbit'"
                          @select="onOrbitSelect"
                        />
                        <p v-else class="chart-empty chart-empty--inline">当前学科暂无章节数据</p>
                      </div>
                    </Transition>

                    <Transition name="tip-fade">
                      <div v-if="focusedChapter" class="chapter-focus-bar num-tabular">
                        <span class="telemetry-tag">已筛选章节</span>
                        <strong>{{ focusedChapter.chapter }}</strong>
                        <span
                          class="pill-badge"
                          :class="focusedChapter.mastery < 50 ? 'pill-badge--vermilion' : focusedChapter.mastery < 70 ? 'pill-badge--amber' : 'pill-badge--jade'"
                        >
                          掌握度 {{ Math.round(focusedChapter.mastery) }}%
                        </span>
                        <button type="button" class="focus-clear" title="清除筛选" @click="focusedChapter = null">
                          <X :size="12" />
                        </button>
                      </div>
                    </Transition>
                  </template>

                  <div v-else-if="mainStageTab === 'trend'" class="chart-wrap">
                    <div ref="lineRef" class="ws-chart-stage" />
                    <p v-if="!trend.length" class="chart-empty">
                      暂无阶段性测验数据，完成两轮以上试卷归因后生成趋势
                    </p>
                  </div>

                  <div v-else class="ws-growth-stage">
                    <GrowthAnalyticsSection :subject="subjectStore.activeSubject" />
                  </div>
                </div>
            </div>

            <!-- 右侧等高配对卡：错题成因结构 + 预测校准 / 学情闭环摘要（永不留黑洞） -->
            <div class="ws-panel ws-errors-panel">
              <div class="ws-err-block">
                <div class="insp-head">
                  <h2 class="insp-title">错题成因结构</h2>
                  <span class="panel-meta num-tabular">共 {{ totalErrorCount }} 题</span>
                </div>
                <div class="donut-layout">
                  <div class="donut-wrap">
                    <div ref="pieRef" class="donut-canvas" />
                    <div class="donut-center num-tabular">
                      <strong>{{ totalErrorCount }}</strong>
                      <span>错题</span>
                    </div>
                  </div>
                  <ul class="donut-legend num-tabular">
                    <li v-if="totalErrorCount === 0" class="legend-item legend-item--empty">
                      <span class="legend-name">当前暂无错因样本</span>
                    </li>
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

              <div class="ws-err-divider" />

              <div v-if="prediction && prediction.items.length" class="ws-err-sub">
                <div class="insp-head">
                  <h3 class="insp-title">预测校准概览</h3>
                  <span class="panel-meta num-tabular" :title="prediction.calibration.note">
                    误差 {{ prediction.calibration.samples ? pct(prediction.calibration.ece) : '—' }}
                  </span>
                </div>
                <ul class="insp-pred-list">
                  <li
                    v-for="item in prediction.items.slice(0, 2)"
                    :key="item.kpCode"
                    class="insp-pred-item"
                    @click="selectInspectorKp({ kpCode: item.kpCode, kpName: item.name, chapter: item.chapter ?? '', mastery: item.mastery, examWeight: item.examWeight }, true)"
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
                      {{ pct(item.mastery) }} · 区间 {{ pct(item.lower) }}–{{ pct(item.upper) }}
                    </div>
                  </li>
                </ul>
              </div>

              <div v-else class="ws-err-sub">
                <div class="insp-head">
                  <h3 class="insp-title">学情闭环摘要</h3>
                  <span class="panel-meta num-tabular">{{ subjectStore.activeLabel }}</span>
                </div>
                <div class="ws-closure-list num-tabular">
                  <div v-for="ring in activityRings" :key="ring.label" class="ws-closure-item">
                    <div class="ws-closure-meta">
                      <span>{{ ring.label }}</span>
                      <b :style="{ color: ring.color }">{{ Math.round(ring.value) }}%</b>
                    </div>
                    <div class="ws-closure-track">
                      <i
                        :style="{
                          width: `${Math.max(4, Math.min(100, Math.round(ring.value)))}%`,
                          background: ring.color
                        }"
                      />
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </section>

          <!-- 行 3：7:5 对称攻克层（左：薄弱考点队列；右：常驻考点根因与提分沙盘，自动预选首项） -->
          <section class="ws-row ws-row--detail">
              <div class="ws-panel ws-kp-list">
                <div class="ws-kp-list__head">
                  <div class="ws-kp-list__title-wrap">
                    <h2 class="panel-title">薄弱知识点攻克队列</h2>
                    <span v-if="focusedChapter" class="ws-filter-chip">
                      {{ focusedChapter.chapter }}
                      <button type="button" aria-label="清除章节筛选" @click="focusedChapter = null">
                        <X :size="11" />
                      </button>
                    </span>
                    <span class="panel-meta num-tabular">{{ filteredWeakList.length }} 项</span>
                  </div>
                  <button type="button" class="text-link" @click="router.push('/task/latest')">
                    前往试卷归因台 <ArrowRight :size="12" />
                  </button>
                </div>

                <div v-if="filteredWeakList.length" class="ws-kp-table">
                  <div class="ws-kp-row ws-kp-row--head" aria-hidden="true">
                    <span>知识点</span>
                    <span>掌握度</span>
                    <span>权重</span>
                    <span style="text-align: right">状态</span>
                  </div>
                  <button
                    v-for="row in filteredWeakList"
                    :key="row.kpCode"
                    type="button"
                    class="ws-kp-row"
                    :class="{ active: inspectedKp?.kpCode === row.kpCode }"
                    @click="selectInspectorKp(row)"
                  >
                    <span class="ws-kp-name">
                      <strong>{{ row.kpName }}</strong>
                      <em>{{ row.chapter }}</em>
                    </span>
                    <span class="ws-kp-mastery num-tabular">
                      <span class="ws-kp-bar">
                        <i
                          :style="{
                            width: `${Math.max(4, Math.min(100, Math.round(row.mastery * 100)))}%`,
                            background: row.mastery < 0.5 ? '#f43f5e' : row.mastery < 0.7 ? '#d4a24c' : '#4ba3e3'
                          }"
                        />
                      </span>
                      <b>{{ Math.round(row.mastery * 100) }}%</b>
                    </span>
                    <span class="ws-kp-weight num-tabular">{{ row.examWeight.toFixed(2) }}</span>
                    <span class="ws-kp-status">
                      <template v-if="inspectedKp?.kpCode === row.kpCode">
                        <em class="is-inspecting">检视中</em>
                      </template>
                      <template v-else>
                        根因溯源 <ArrowRight :size="12" />
                      </template>
                    </span>
                  </button>
                </div>
                <div v-else-if="focusedChapter && overview.weakTopList?.length" class="ws-empty-inline">
                  <span>章节「{{ focusedChapter.chapter }}」下暂无薄弱考点。</span>
                  <button type="button" class="text-link" @click="focusedChapter = null">查看全部</button>
                </div>
                <p v-else class="ws-empty-inline">当前学科暂无薄弱考点，上传试卷归因后自动排序。</p>
              </div>

            <!-- 右侧常驻：考点根因与提分沙盘 -->
            <aside ref="kpInspectorRef" class="ws-panel ws-kp-inspector" aria-label="考点根因与提分沙盘">
              <Transition name="insp-morph" mode="out-in">
                <div v-if="inspectedKp" :key="inspectedKp.kpCode" class="insp-pane">
                  <div class="insp-kp-topbar">
                    <div class="insp-kp-header">
                      <h2 class="insp-kp-name">{{ inspectedKp.kpName }}</h2>
                      <div class="insp-kp-meta num-tabular">
                        <span v-if="inspectedKp.chapter" class="ws-chip">{{ inspectedKp.chapter }}</span>
                        <span class="ws-chip ws-chip--accent">掌握 {{ Math.round(inspectedKp.mastery * 100) }}%</span>
                        <span v-if="inspectedKp.examWeight > 0" class="ws-chip">权重 {{ inspectedKp.examWeight.toFixed(2) }}</span>
                      </div>
                    </div>
                    <button
                      type="button"
                      class="insp-expand-btn"
                      @click="openKpGraph(inspectedKp.kpCode, inspectedKp.kpName)"
                    >
                      <Maximize2 :size="12" />展开大图
                    </button>
                  </div>

                  <p v-if="inspectedPrediction" class="insp-interval-note num-tabular">
                    90% 置信区间 {{ pct(inspectedPrediction.lower) }}–{{ pct(inspectedPrediction.upper) }} · 把握度 {{ pct(inspectedPrediction.confidence) }}
                  </p>

                  <section v-loading="inspectorGraphLoading" class="insp-sub">
                    <div class="insp-head">
                      <h3 class="insp-title">先修根因链</h3>
                      <span class="panel-meta num-tabular">{{ inspectorPrereqNodes.length }} 个节点</span>
                    </div>
                    <ul v-if="inspectorPrereqNodes.length" class="insp-prereq-list">
                      <li
                        v-for="node in inspectorPrereqNodes"
                        :key="node.code"
                        class="insp-prereq-item"
                        :class="{ 'is-root': node.isRootCause, 'is-target': node.depth === 0 }"
                      >
                        <span class="insp-prereq-depth num-tabular">L{{ node.depth }}</span>
                        <span class="insp-prereq-copy">
                          <strong>{{ node.name }}</strong>
                          <em>{{ node.chapter }}</em>
                        </span>
                        <span v-if="node.isRootCause" class="insp-root-tag">根因</span>
                        <span class="insp-prereq-pct num-tabular">{{ Math.round(node.mastery * 100) }}%</span>
                      </li>
                    </ul>
                    <p v-else-if="!inspectorGraphLoading" class="insp-empty">暂无上游先修依赖节点。</p>
                  </section>

                  <section v-loading="inspectorWhatIfLoading" class="insp-sub">
                    <div class="insp-head">
                      <h3 class="insp-title">提分沙盘推演</h3>
                      <span v-if="inspectorWhatIf" class="whatif-gain num-tabular">+{{ pct(inspectorWhatIf.gain) }}</span>
                    </div>
                    <template v-if="inspectorWhatIf">
                      <div class="whatif-projection num-tabular">
                        <span class="whatif-now">{{ pct(inspectorWhatIf.current) }}</span>
                        <ArrowRight :size="14" class="whatif-arrow" />
                        <span class="whatif-after">{{ pct(inspectorWhatIf.projected) }}</span>
                        <span class="whatif-note">补至 {{ pct(inspectorWhatIf.targetLevel) }}</span>
                      </div>
                      <div class="whatif-gauge" aria-hidden="true">
                        <div
                          class="whatif-gauge__proj"
                          :style="{ width: `${Math.min(100, Math.round(inspectorWhatIf.projected * 100))}%` }"
                        />
                        <div
                          class="whatif-gauge__now"
                          :style="{ width: `${Math.min(100, Math.round(inspectorWhatIf.current * 100))}%` }"
                        />
                      </div>
                      <ul v-if="inspectorWhatIf.steps.length" class="insp-step-list num-tabular">
                        <li v-for="step in inspectorWhatIf.steps" :key="step.kpCode">
                          <span class="insp-step-name">{{ step.name }}</span>
                          <span class="insp-step-gap">缺口 {{ pct(step.gap) }}</span>
                          <span class="whatif-contrib">+{{ pct(step.contribution) }}</span>
                        </li>
                      </ul>
                      <p v-else class="whatif-empty-tip">上游先修已达到目标水平，无额外可压缩缺口。</p>
                    </template>
                    <p v-else-if="!inspectorWhatIfLoading" class="insp-empty">暂无可推演的反事实路径。</p>
                  </section>

                  <div class="insp-footer-actions">
                    <el-button size="small" @click="router.push('/task/latest')">试卷归因台</el-button>
                    <el-button size="small" type="primary" @click="router.push('/review')">进入复习</el-button>
                  </div>
                </div>

                <div v-else key="empty" class="ws-kp-empty">
                  <GitBranch :size="18" style="color: #4ba3e3" />
                  <p>当前学科暂无薄弱考点，上传试卷完成归因后，这里会自动展示首要根因链与提分沙盘。</p>
                </div>
              </Transition>
            </aside>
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
              <ActivityRings :rings="activityRings" :size="148" />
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

      <el-dialog v-model="graphDialogOpen" append-to-body :title="activeKpTitle" width="880px">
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

/* ============ Master-Detail 工作台与右侧 Sticky Inspector ============ */
.ws-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding: 4px 0 16px;
  margin-bottom: 8px;
  min-width: 0;
  max-width: 100%;
  box-sizing: border-box;
}

.ws-header__left {
  min-width: 0;
  flex: 1;
}

.ws-title {
  margin: 0;
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.03em;
  line-height: 1.2;
  color: #f8fafc;
}

.ws-meta {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--ink-muted);
}

/* 统一四列指标带 */
.ws-kpi-strip {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) repeat(3, minmax(0, 1fr));
  margin-bottom: 16px;
  border: 1px solid rgba(148, 163, 184, 0.14);
  border-radius: 10px;
  background: rgba(15, 23, 36, 0.72);
  overflow: hidden;
  min-width: 0;
  max-width: 100%;
  box-sizing: border-box;
}

.ws-kpi {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 6px;
  padding: 13px 16px;
  min-width: 0;
  border-right: 1px solid rgba(148, 163, 184, 0.12);
  box-sizing: border-box;
}

.ws-kpi:last-child {
  border-right: none;
}

.ws-kpi--action {
  border-top: none;
  border-bottom: none;
  border-left: none;
  background: transparent;
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: background-color 0.15s ease;
}

.ws-kpi--action:hover {
  background: rgba(244, 63, 94, 0.06);
}

.ws-kpi__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}

.ws-kpi__label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--ink-muted);
}

.ws-kpi__label--alert {
  color: #fda4af;
}

.ws-kpi__delta {
  margin-left: auto;
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  color: #2dd4bf;
}

.ws-kpi__delta.down {
  color: #fda4af;
}

.ws-bench-switch {
  display: inline-flex;
  gap: 2px;
  padding: 1px;
  border-radius: 5px;
  background: rgba(10, 16, 26, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.14);
}

.ws-bench-switch button {
  padding: 1px 6px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--ink-muted);
  font-size: 11.5px;
  font-family: var(--font-mono);
  cursor: pointer;
}

.ws-bench-switch button.active {
  background: rgba(56, 189, 248, 0.2);
  color: #edf5fe;
  font-weight: 600;
}

.ws-kpi__val-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.ws-kpi__val {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.1;
  letter-spacing: -0.02em;
  color: var(--ink-primary);
}

.ws-kpi__val--lg {
  font-size: 30px;
}

.ws-kpi__val .ws-kpi__unit {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--ink-muted);
  margin-left: 3px;
}

.ws-kpi__val--teal {
  color: #2dd4bf;
}

.ws-kpi__val--coral {
  color: #fda4af;
}

.ws-kpi__hint {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.ws-kpi__hint em {
  font-style: normal;
  font-weight: 600;
}

.ws-kpi__hint em.up {
  color: #2dd4bf;
}

.ws-kpi__hint em.down {
  color: #fda4af;
}

.ws-kpi__sub {
  font-size: 11.5px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ws-bench-bar {
  position: relative;
  height: 4px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.14);
  margin-top: 2px;
}

.ws-bench-bar__fill {
  height: 100%;
  border-radius: 99px;
  background: #4ba3e3;
  transition: width 0.55s cubic-bezier(0.22, 1, 0.36, 1);
}

.ws-bench-bar__fill.is-amber {
  background: #d4a24c;
}

.ws-bench-bar__fill.is-vermilion {
  background: #f43f5e;
}

.ws-bench-bar__tick {
  position: absolute;
  top: -2px;
  bottom: -2px;
  width: 1.5px;
  background: rgba(241, 245, 249, 0.72);
}

/* 两行等高 7:5 网格（与上方 Bento 同用 12 列纵缝，杜绝右侧黑洞） */
.ws-row {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 16px;
  align-items: stretch;
  min-width: 0;
  max-width: 100%;
  box-sizing: border-box;
}

.ws-row--charts {
  margin-bottom: 16px;
}

.ws-stage,
.ws-kp-list {
  grid-column: span 7;
  display: flex;
  flex-direction: column;
}

.ws-errors-panel,
.ws-kp-inspector {
  grid-column: span 5;
  display: flex;
  flex-direction: column;
}

.ws-errors-panel {
  justify-content: space-between;
  gap: 14px;
}

.ws-err-divider {
  height: 1px;
  background: rgba(148, 163, 184, 0.11);
}

.ws-err-sub {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.ws-closure-list {
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.ws-closure-item {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.ws-closure-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--ink-secondary);
}

.ws-closure-meta b {
  font-size: 12.5px;
  font-weight: 650;
}

.ws-closure-track {
  height: 5px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.14);
  overflow: hidden;
}

.ws-closure-track i {
  display: block;
  height: 100%;
  border-radius: 99px;
  transition: width 0.55s cubic-bezier(0.22, 1, 0.36, 1);
}

.ws-kp-inspector .insp-pane {
  display: flex;
  flex-direction: column;
  gap: 14px;
  flex: 1;
}

.ws-kp-inspector .insp-kp-topbar {
  padding: 0 0 12px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.11);
  background: transparent;
  align-items: flex-start;
}

.ws-kp-inspector .insp-sub {
  padding-top: 2px;
}

.ws-kp-inspector .insp-footer-actions {
  margin-top: auto;
  padding: 12px 0 0;
  border-top: 1px solid rgba(148, 163, 184, 0.11);
  background: transparent;
}

.ws-kp-empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  text-align: center;
  padding: 28px 18px;
  color: var(--ink-muted);
  font-size: 12.5px;
  line-height: 1.6;
}

.ws-panel {
  border: none;
  border-radius: 18px;
  background: linear-gradient(160deg, rgba(20, 31, 47, 0.88) 0%, rgba(12, 20, 32, 0.92) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.06),
    0 10px 28px -16px rgba(2, 6, 14, 0.72);
  padding: 18px 20px;
  min-width: 0;
  max-width: 100%;
  box-sizing: border-box;
}

.ws-stage__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-bottom: 12px;
  margin-bottom: 12px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.12);
}

.ws-tabs {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}

.ws-tabs button {
  padding: 5px 11px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--ink-muted);
  font-size: 12.5px;
  font-weight: 500;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.ws-tabs button:hover {
  color: var(--ink-primary);
  background: rgba(148, 163, 184, 0.08);
}

.ws-tabs button.active {
  background: rgba(56, 189, 248, 0.16);
  color: #edf5fe;
  font-weight: 600;
}

.ws-stage__right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.ws-hud {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.ws-hud strong {
  color: #7dd3fc;
}

.ws-chart-stage {
  width: 100%;
  height: 270px;
}

.ws-orbit-stage {
  min-height: 270px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.ws-core-stage {
  height: 310px;
  min-width: 0;
}

.ws-growth-stage {
  min-width: 0;
  overflow-x: auto;
}

/* 薄弱考点结构化列表 */
.ws-kp-list__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}

.ws-kp-list__title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ws-filter-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 99px;
  font-size: 11.5px;
  color: #7dd3fc;
  background: rgba(56, 189, 248, 0.12);
  border: 1px solid rgba(56, 189, 248, 0.25);
}

.ws-filter-chip button {
  display: inline-flex;
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  padding: 0;
}

.ws-kp-table {
  display: flex;
  flex-direction: column;
}

.ws-kp-row {
  display: grid;
  grid-template-columns: minmax(0, 1.8fr) minmax(110px, 0.95fr) 64px 92px;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 10px 10px;
  border: none;
  border-top: 1px solid rgba(148, 163, 184, 0.1);
  background: transparent;
  color: var(--ink-primary);
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: background-color 0.14s ease;
  box-sizing: border-box;
}

.ws-kp-row:hover {
  background: rgba(148, 163, 184, 0.06);
}

.ws-kp-row.active {
  background: rgba(56, 189, 248, 0.1);
}

.ws-kp-row--head {
  padding-top: 4px;
  padding-bottom: 8px;
  border-top: none;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--ink-subtle);
  cursor: default;
}

.ws-kp-row--head:hover {
  background: transparent;
}

.ws-kp-name {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.ws-kp-name strong {
  font-size: 13px;
  font-weight: 550;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ws-kp-name em {
  font-style: normal;
  font-size: 11.5px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ws-kp-mastery {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.ws-kp-bar {
  flex: 1;
  height: 5px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.14);
  overflow: hidden;
}

.ws-kp-bar i {
  display: block;
  height: 100%;
  border-radius: 99px;
}

.ws-kp-mastery b {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
  width: 34px;
  text-align: right;
  flex-shrink: 0;
}

.ws-kp-weight {
  font-size: 12px;
  color: var(--ink-muted);
}

.ws-kp-status {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 3px;
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
}

.ws-kp-status .is-inspecting {
  font-style: normal;
  color: #7dd3fc;
  font-weight: 600;
}

.ws-empty-inline {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 12px 0 4px;
  font-size: 12px;
  color: var(--ink-muted);
}

/* 右侧 Sticky Inspector */
.ws-inspector {
  grid-column: span 5;
  position: sticky;
  top: 16px;
  border: none;
  border-radius: 18px;
  background: linear-gradient(160deg, rgba(20, 31, 47, 0.88) 0%, rgba(12, 20, 32, 0.92) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.06),
    0 10px 28px -16px rgba(2, 6, 14, 0.72);
  display: flex;
  flex-direction: column;
  min-width: 0;
  max-width: 100%;
  box-sizing: border-box;
  overflow: hidden;
}

.insp-section {
  padding: 14px 15px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.12);
  min-width: 0;
}

.insp-section:last-child {
  border-bottom: none;
}

.insp-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}

.insp-title {
  margin: 0;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.insp-pred-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.insp-pred-item {
  padding: 8px 10px;
  border-radius: 7px;
  border: 1px solid rgba(148, 163, 184, 0.12);
  background: rgba(10, 16, 26, 0.42);
  cursor: pointer;
  transition: border-color 0.14s ease, background-color 0.14s ease;
}

.insp-pred-item:hover {
  border-color: rgba(56, 189, 248, 0.42);
  background: rgba(56, 189, 248, 0.06);
}

.insp-kp-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 14px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.12);
  background: rgba(10, 16, 26, 0.35);
}

.insp-back-btn,
.insp-expand-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--ink-muted);
  font-size: 11.5px;
  font-family: var(--font-sans);
  cursor: pointer;
}

.insp-back-btn:hover,
.insp-expand-btn:hover {
  color: var(--ink-primary);
  background: rgba(148, 163, 184, 0.1);
}

.insp-kp-name {
  margin: 0;
  font-size: 15px;
  font-weight: 650;
  line-height: 1.35;
  color: var(--ink-primary);
}

.insp-kp-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.ws-chip {
  padding: 2px 7px;
  border-radius: 5px;
  font-size: 11.5px;
  color: var(--ink-secondary);
  background: rgba(148, 163, 184, 0.1);
}

.ws-chip--accent {
  color: #7dd3fc;
  background: rgba(56, 189, 248, 0.14);
}

.insp-interval-note {
  margin: 8px 0 0;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.insp-prereq-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.insp-prereq-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 9px;
  border-radius: 6px;
  background: rgba(10, 16, 26, 0.42);
  border: 1px solid rgba(148, 163, 184, 0.1);
}

.insp-prereq-item.is-root {
  border-color: rgba(244, 63, 94, 0.36);
  background: rgba(244, 63, 94, 0.08);
}

.insp-prereq-item.is-target {
  border-color: rgba(56, 189, 248, 0.32);
}

.insp-prereq-depth {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-subtle);
  flex-shrink: 0;
}

.insp-prereq-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.insp-prereq-copy strong {
  font-size: 12px;
  font-weight: 550;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.insp-prereq-copy em {
  font-style: normal;
  font-size: 11.5px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.insp-root-tag {
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 11.5px;
  font-weight: 600;
  color: #fda4af;
  background: rgba(244, 63, 94, 0.16);
  flex-shrink: 0;
}

.insp-prereq-pct {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  flex-shrink: 0;
}

.insp-step-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.insp-step-list li {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  padding: 5px 0;
  border-bottom: 1px solid rgba(148, 163, 184, 0.1);
}

.insp-step-list li:last-child {
  border-bottom: none;
}

.insp-step-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--ink-secondary);
}

.insp-step-gap {
  font-size: 11.5px;
  color: var(--ink-subtle);
  flex-shrink: 0;
}

.insp-empty {
  margin: 0;
  font-size: 12px;
  color: var(--ink-muted);
}

.insp-footer-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  padding: 12px 15px;
  background: rgba(10, 16, 26, 0.35);
}

@media (max-width: 1120px) {
  .ws-kpi-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .ws-kpi:nth-child(2) {
    border-right: none;
  }
  .ws-kpi:nth-child(1),
  .ws-kpi:nth-child(2) {
    border-bottom: 1px solid rgba(148, 163, 184, 0.12);
  }
  .ws-row {
    grid-template-columns: 1fr;
  }
  .ws-stage,
  .ws-kp-list,
  .ws-errors-panel,
  .ws-kp-inspector {
    grid-column: 1 / -1;
  }
}

@media (max-width: 720px) {
  .ws-kp-row {
    grid-template-columns: minmax(0, 1fr) 92px;
  }
  .ws-kp-row--head span:nth-child(3),
  .ws-kp-row--head span:nth-child(4),
  .ws-kp-weight,
  .ws-kp-status {
    display: none;
  }
}

/* ============ Editorial Bento 错落展板拼盘（无框雕塑感 · 与下方 7:5 纵缝对齐） ============ */
.bento-mosaic {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  grid-template-rows: minmax(146px, auto) minmax(186px, auto);
  gap: 16px;
  margin-bottom: 16px;
  min-width: 0;
  max-width: 100%;
  box-sizing: border-box;
}

.bm-card {
  position: relative;
  border: none;
  border-radius: 18px;
  background: linear-gradient(160deg, rgba(20, 31, 47, 0.88) 0%, rgba(12, 20, 32, 0.92) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.06),
    0 10px 28px -16px rgba(2, 6, 14, 0.72);
  padding: 16px 18px;
  min-width: 0;
  max-width: 100%;
  box-sizing: border-box;
  overflow: hidden;
  animation: bentoReveal 0.48s cubic-bezier(0.22, 1, 0.36, 1) both;
  animation-delay: calc(var(--reveal-i, 0) * 55ms);
  transition: box-shadow 0.22s ease, transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}

.bm-card::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  pointer-events: none;
  opacity: 0;
  background: radial-gradient(
    300px circle at var(--mx, 50%) var(--my, 0%),
    rgba(125, 211, 252, 0.1),
    transparent 65%
  );
  transition: opacity 0.24s ease;
}

.bm-card:hover::before {
  opacity: 1;
}

.bm-card:hover {
  box-shadow:
    inset 0 1px 0 rgba(186, 230, 253, 0.14),
    0 14px 32px -14px rgba(2, 6, 14, 0.8);
}

@keyframes bentoReveal {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.bm-card__head {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.bm-kicker {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 550;
  letter-spacing: 0.02em;
  color: var(--ink-muted);
}

.bm-kicker.is-alert {
  color: #fda4af;
}

/* 7×2 C 位主视觉 */
.bm-hero {
  grid-column: span 7;
  grid-row: span 2;
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(240px, 1fr);
  gap: 10px;
  padding: 22px 24px;
  box-shadow:
    inset 0 1px 0 rgba(186, 230, 253, 0.12),
    0 14px 36px -18px rgba(2, 6, 14, 0.8);
  background:
    radial-gradient(ellipse 75% 70% at 12% 14%, rgba(56, 189, 248, 0.12), transparent 65%),
    radial-gradient(circle at 82% 52%, rgba(56, 189, 248, 0.08), transparent 58%),
    linear-gradient(155deg, rgba(21, 33, 50, 0.94) 0%, rgba(11, 18, 30, 0.96) 100%);
}

.bm-hero__copy {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 14px;
  min-width: 0;
}

.bm-hero__top {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.bm-display-num {
  display: flex;
  align-items: baseline;
  gap: 1px;
  margin-top: 2px;
}

.bm-num-int {
  font-size: 92px;
  font-weight: 800;
  line-height: 0.9;
  letter-spacing: -0.055em;
  color: #f8fafc;
}

.bm-num-int.inst-val--vermilion {
  color: #fff1f2;
  text-shadow: 0 0 42px rgba(244, 63, 94, 0.28);
}

.bm-num-int.inst-val--amber {
  color: #fef3c7;
}

.bm-num-int.inst-val--cyan {
  color: #e0f2fe;
}

.bm-num-dec {
  font-size: 36px;
  font-weight: 300;
  line-height: 1;
  letter-spacing: -0.02em;
  color: var(--ink-muted);
}

.bm-num-dec small {
  font-size: 18px;
  margin-left: 2px;
  color: var(--ink-subtle);
}

.bm-hero__bench {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.bm-diagnosis {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-secondary);
}

.bm-diagnosis em {
  font-style: normal;
  font-weight: 650;
}

.bm-diagnosis em.up {
  color: #2dd4bf;
}

.bm-diagnosis em.down {
  color: #fda4af;
}

.bm-root-pill {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  padding: 9px 12px;
  border-radius: 10px;
  border: 1px solid rgba(244, 63, 94, 0.28);
  background: rgba(244, 63, 94, 0.08);
  color: var(--ink-primary);
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: background-color 0.16s ease, border-color 0.16s ease, transform 0.16s ease;
}

.bm-root-pill:hover {
  background: rgba(244, 63, 94, 0.14);
  border-color: rgba(244, 63, 94, 0.52);
  transform: translateX(2px);
}

.bm-root-pill--calm {
  cursor: default;
  border-color: rgba(148, 163, 184, 0.16);
  background: rgba(148, 163, 184, 0.06);
}

.bm-root-pill--calm:hover {
  transform: none;
  border-color: rgba(148, 163, 184, 0.16);
  background: rgba(148, 163, 184, 0.06);
}

.bm-root-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #f43f5e;
  box-shadow: 0 0 10px rgba(244, 63, 94, 0.8);
  flex-shrink: 0;
}

.bm-root-text {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: baseline;
  gap: 7px;
  overflow: hidden;
}

.bm-root-text b {
  font-size: 11.5px;
  font-weight: 600;
  color: #fda4af;
  flex-shrink: 0;
}

.bm-root-text strong {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.bm-root-text em {
  font-style: normal;
  font-size: 11.5px;
  color: #fda4af;
  flex-shrink: 0;
  margin-left: auto;
}

.bm-root-arrow {
  color: #fda4af;
  flex-shrink: 0;
}

.bm-hero__art {
  position: relative;
  z-index: 1;
  margin: -20px -22px -20px -8px;
  min-height: 310px;
  min-width: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

/* 磨砂行动轨（3列×1行） */
.bm-actions {
  grid-column: span 3;
  grid-row: span 1;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.bm-act-list {
  position: relative;
  z-index: 1;
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.bm-act-row {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  padding: 8px 4px;
  border: none;
  border-top: 1px solid rgba(148, 163, 184, 0.11);
  background: transparent;
  text-align: left;
  cursor: pointer;
  color: var(--ink-primary);
  font-family: var(--font-sans);
  transition: background-color 0.14s ease, padding-left 0.16s ease;
}

.bm-act-row:first-child {
  border-top: none;
}

.bm-act-row:hover {
  background: rgba(148, 163, 184, 0.05);
  padding-left: 8px;
}

.bm-act-idx {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 600;
  flex-shrink: 0;
}

.bm-act-idx.is-coral {
  color: #fda4af;
}

.bm-act-idx.is-blue {
  color: #7dd3fc;
}

.bm-act-idx.is-teal {
  color: #5eead4;
}

.bm-act-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.bm-act-copy strong {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.bm-act-copy span {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.bm-act-arrow {
  color: var(--ink-subtle);
  flex-shrink: 0;
  transition: transform 0.16s ease, color 0.16s ease;
}

.bm-act-row:hover .bm-act-arrow {
  transform: translateX(3px);
  color: var(--ink-primary);
}

.bm-act-foot {
  position: relative;
  z-index: 1;
  padding-top: 10px;
  border-top: 1px solid rgba(148, 163, 184, 0.1);
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.bm-act-foot b {
  color: var(--ink-secondary);
}

/* 宣言砖（5列×1行）：待复习>0 朱砂陶瓷，清零态翡翠青瓷 */
.bm-tile-review {
  grid-column: span 5;
  grid-row: span 1;
  padding: 18px 22px;
  display: flex;
  flex-direction: row;
  align-items: stretch;
  justify-content: space-between;
  gap: 16px;
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  border: none;
  background: linear-gradient(135deg, #e11d48 0%, #9f1239 58%, #4c0519 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.24),
    0 12px 30px -14px rgba(225, 29, 72, 0.45);
}

.bm-tile-review:hover {
  transform: translateY(-1px);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.34),
    0 16px 34px -14px rgba(225, 29, 72, 0.56);
}

.bm-tile-review.is-clear {
  background: linear-gradient(135deg, #0d9488 0%, #115e59 58%, #042f2e 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.22),
    0 12px 30px -14px rgba(13, 148, 136, 0.42);
}

.bm-tile-review.is-clear:hover {
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.32),
    0 16px 34px -14px rgba(13, 148, 136, 0.52);
}

.bm-review-left {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-width: 0;
}

.bm-review-right {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  justify-content: space-between;
  min-width: 0;
  flex: 1;
}

.bm-review-cta {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 600;
  color: rgba(255, 255, 255, 0.92);
}

.bm-kicker.is-on-crimson {
  color: rgba(255, 241, 242, 0.88);
}

.beacon-pulse--white {
  background: #ffffff;
  box-shadow: 0 0 8px rgba(255, 255, 255, 0.9);
}

.bm-big-stat {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: baseline;
  gap: 6px;
  font-size: 62px;
  font-weight: 800;
  line-height: 0.92;
  letter-spacing: -0.05em;
  color: #ffffff;
  margin-top: 6px;
}

.bm-unit {
  font-size: 14px;
  font-weight: 500;
  color: rgba(255, 255, 255, 0.8);
  letter-spacing: 0;
}

.bm-unit.is-on-crimson {
  color: rgba(255, 241, 242, 0.85);
}

.bm-tile-sub {
  position: relative;
  z-index: 1;
  font-size: 11.5px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.bm-tile-sub.is-on-crimson {
  color: rgba(255, 241, 242, 0.8);
}

.bm-pulse-svg {
  width: 100%;
  max-width: 190px;
  height: 40px;
  pointer-events: none;
  opacity: 0.95;
}

/* 哑光黑曜石精密砖（2列×1行）：归档档案 + 校对闭环 */
.bm-tile-archive {
  grid-column: span 2;
  grid-row: span 1;
  padding: 16px 15px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
  border: none;
  background: #080c13;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.05),
    0 10px 26px -16px rgba(0, 0, 0, 0.85);
}

.bm-arch-top {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}

.bm-arch-val {
  font-size: 20px;
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: -0.02em;
  color: #f1f5f9;
  white-space: nowrap;
}

.bm-arch-bottom {
  position: relative;
  z-index: 1;
  padding-top: 9px;
  border-top: 1px solid rgba(148, 163, 184, 0.12);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.bm-arch-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.bm-arch-meta b.is-teal {
  color: #2dd4bf;
  font-weight: 650;
}

.bm-arch-bar {
  height: 4px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.14);
  overflow: hidden;
}

.bm-arch-bar i {
  display: block;
  height: 100%;
  border-radius: 99px;
  background: #2dd4bf;
  transition: width 0.55s cubic-bezier(0.22, 1, 0.36, 1);
}

/* Inspector 变形过渡 */
.insp-pane {
  display: flex;
  flex-direction: column;
}

.insp-morph-enter-active,
.insp-morph-leave-active {
  transition: opacity 0.18s ease, transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}

.insp-morph-enter-from {
  opacity: 0;
  transform: translateY(6px);
}

.insp-morph-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

@media (max-width: 1220px) {
  .bento-mosaic {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    grid-template-rows: auto;
  }
  .bm-hero,
  .bm-tile-review {
    grid-column: 1 / -1;
    grid-row: auto;
  }
  .bm-tile-archive,
  .bm-actions {
    grid-column: span 1;
    grid-row: auto;
  }
}

@media (max-width: 900px) {
  .bento-mosaic {
    grid-template-columns: 1fr;
  }
  .bm-hero {
    grid-template-columns: 1fr;
  }
  .bm-hero__art {
    margin: 0;
    min-height: 230px;
  }
  .bm-tile-review {
    flex-direction: column;
  }
  .bm-review-right {
    align-items: flex-start;
  }
  .bm-num-int {
    font-size: 68px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .bm-card,
  .insp-morph-enter-active,
  .insp-morph-leave-active {
    animation: none !important;
    transition: none !important;
  }
}
</style>
