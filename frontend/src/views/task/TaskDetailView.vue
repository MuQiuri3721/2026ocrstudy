<script setup lang="ts">
import { computed, nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSwipe } from '@vueuse/core'
import { toast } from 'vue-sonner'
import { Splitpanes, Pane } from 'splitpanes'
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock3,
  Download,
  Edit3,
  Eye,
  FolderTree,
  GitBranch,
  Lightbulb,
  PenTool,
  Printer,
  RefreshCw,
  Send,
  Share2,
  ShieldCheck,
  Sparkles,
  XCircle
} from 'lucide-vue-next'
import { api } from '@/api/client'
import LoadErrorState from '@/components/LoadErrorState.vue'
import { useLoadError } from '@/composables/useLoadError'
import type {
  ParseTaskItem,
  QuestionItem,
  SocraticHintResponse,
  TaskAnalysisBundle,
  VariantPracticeResponse,
  VariantQuestionItem
} from '@/types/domain'
import { triggerMarkdownDownload } from '@/utils/markdownExport'
import { triggerBlobDownload } from '@/utils/obsidianVault'
import { formatTaskStatus } from '@/utils/displayLabels'
import { shareStudySummary, triggerHaptic } from '@/utils/deviceCapabilities'
import { useSubjectStore } from '@/stores/subject'
import { releaseViewport, useViewport } from '@/composables/useViewport'
import ImageBboxViewer from '@/components/ImageBboxViewer.vue'
import MathText from '@/components/MathText.vue'
import PrerequisiteGraph from '@/components/PrerequisiteGraph.vue'
import CitationDrawer from '@/components/CitationDrawer.vue'
import QuestionReviewDrawer from '@/components/QuestionReviewDrawer.vue'
import TabletScratchpad from '@/components/tablet/TabletScratchpad.vue'
import GlassTabs from '@/components/motion/GlassTabs.vue'
import NotesHighlighter from '@/components/motion/NotesHighlighter.vue'
import OpticalClickSpark from '@/components/motion/OpticalClickSpark.vue'
import TransferGlowOverlay from '@/components/motion/TransferGlowOverlay.vue'

const route = useRoute()
const router = useRouter()
const subjectStore = useSubjectStore()
const { isMobile, isTablet } = useViewport()
// 手机端默认展开原卷缩略图：拍完照/上传解析完成后第一眼即可看到自己拍的卷面
const mobilePageExpanded = ref(true)
const mobileImageLightboxOpen = ref(false)
const mobileSwipeEl = ref<HTMLElement | null>(null)
const scratchpadOpen = ref(false)

const loading = ref(true)
const reanalyzing = ref(false)
const retryingTask = ref(false)
const exportingMd = ref(false)
const task = ref<ParseTaskItem | null>(null)
let statusPollTimer: number | null = null
const questions = ref<QuestionItem[]>([])
const analysis = ref<TaskAnalysisBundle | null>(null)
const variants = ref<VariantQuestionItem[]>([])

const filterMode = ref<'all' | 'wrong' | 'review'>('all')
const selectedQuestionId = ref<number | null>(null)
const activeTab = ref<'diagnosis' | 'graph' | 'variants' | 'socratic'>('diagnosis')
const reanalyzeGlow = ref(false)
const detailTabOptions = computed(() => [
  { value: 'diagnosis', label: '双校验归因与溯源' },
  { value: 'graph', label: '先修链根因图谱' },
  { value: 'variants', label: '变式微测', badge: selectedVariants.value.length },
  { value: 'socratic', label: '苏格拉底启发' }
])
const mobileDetailTabOptions = computed(() => [
  { value: 'diagnosis', label: '归因溯源' },
  { value: 'graph', label: '先修链' },
  { value: 'variants', label: '变式微测', badge: selectedVariants.value.length },
  { value: 'socratic', label: '苏格拉底' }
])
const revealedVariants = ref<Record<number, boolean>>({})
const variantAnswers = ref<Record<number, string>>({})
const variantPracticeState = ref<Record<number, VariantPracticeResponse>>({})
const practicingVariantId = ref<number | null>(null)

const socraticLoading = ref(false)
const socraticStep = ref<1 | 2 | 3>(1)
const socraticThought = ref('')
const socraticHistory = ref<Record<number, SocraticHintResponse[]>>({})
const exportingVault = ref(false)

const citationOpen = ref(false)
const activeChunkCode = ref<string | null>(null)
const activeSupportSim = ref<number | null>(null)
const reviewOpen = ref(false)
const enqueuedIds = ref<Record<number, boolean>>({})
const activeBlobUrls: string[] = []
const pageImagesLoading = ref(false)
/* 同一任务的页图 Blob 只拉一次：重跑归因 / 任务详情刷新时复用缓存，
   页图请求并发执行，避免逐页串行等待造成首屏卷面空白。 */
const pageImagePromises = new Map<string, Promise<string | null>>()
let hydrateOwnerTaskId: number | null = null

function clearBlobUrls() {
  while (activeBlobUrls.length) {
    const u = activeBlobUrls.pop()
    if (u) URL.revokeObjectURL(u)
  }
  pageImagePromises.clear()
}

async function loadPageImage(taskId: number, page: NonNullable<ParseTaskItem['pages']>[number], type: 'raw' | 'processed') {
  const key = `${taskId}:${page.pageNo}:${type}`
  let job = pageImagePromises.get(key)
  if (!job) {
    job = api.fetchPageImageBlobUrl(taskId, page.pageNo, type).then((url) => {
      if (!url) {
        pageImagePromises.delete(key)
        return null
      }
      if (hydrateOwnerTaskId !== taskId) {
        URL.revokeObjectURL(url)
        return null
      }
      activeBlobUrls.push(url)
      return url
    })
    pageImagePromises.set(key, job)
  }
  const url = await job
  // 任务已切换或组件已卸载时丢弃回写，避免旧任务页图串到新任务
  if (!url || hydrateOwnerTaskId !== taskId) return
  if (type === 'raw') page.rawImageUrl = url
  else page.processedImageUrl = url
}

async function hydrateServerPageImages(t: ParseTaskItem) {
  /* 必须写 task.value 上的响应式代理，直接改入参 t 不会触发视图更新（页图会一直停在占位） */
  const pages = task.value?.id === t.id ? task.value.pages : t.pages
  if (!pages?.length) return
  const jobs: Promise<void>[] = []
  for (const p of pages) {
    if (p.serverRawPath && !p.rawImageUrl) jobs.push(loadPageImage(t.id, p, 'raw'))
    if (p.serverProcessedPath && !p.processedImageUrl) jobs.push(loadPageImage(t.id, p, 'processed'))
  }
  if (!jobs.length) return
  pageImagesLoading.value = true
  try {
    await Promise.all(jobs)
  } finally {
    if (hydrateOwnerTaskId === t.id) {
      pageImagesLoading.value = false
    }
  }
}

async function handleEnqueueReview() {
  if (!selectedQuestion.value || !task.value) return
  try {
    const qa = selectedAnalysis.value
    const citations = qa ? Array.from(new Set(qa.claims.flatMap((c) => c.chunkCodes))) : []
    const res = await api.enqueueReviewFromQuestion(
      selectedQuestion.value,
      task.value.fileName,
      qa?.errorType || '待确认',
      qa?.diagnosticAdvice || '',
      citations
    )
    enqueuedIds.value[selectedQuestion.value.id] = true
    toast.success(
      res.added
        ? `已将第 ${selectedQuestion.value.qid} 题加入 FSRS 今日复习队列（当前待复习 ${res.totalDue} 题）`
        : `第 ${selectedQuestion.value.qid} 题已在今日 FSRS 复习队列中`
    )
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '加入 FSRS 复习队列失败')
  }
}

function handleKeyNav(e: KeyboardEvent) {
  const target = e.target as HTMLElement | null
  const tag = target?.tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA' || target?.isContentEditable || reviewOpen.value) return
  if (e.metaKey || e.ctrlKey || e.altKey) return

  if (e.key === 'e' || e.key === 'E') {
    if (selectedQuestion.value) {
      e.preventDefault()
      reviewOpen.value = true
    }
    return
  }
  const tabMap: Record<string, typeof activeTab.value> = {
    '1': 'diagnosis',
    '2': 'graph',
    '3': 'variants',
    '4': 'socratic'
  }
  if (tabMap[e.key]) {
    e.preventDefault()
    activeTab.value = tabMap[e.key]
    return
  }

  const list = filteredQuestions.value
  if (!list.length) return
  const idx = list.findIndex((q) => q.id === selectedQuestionId.value)
  if (e.key === 'ArrowRight') {
    const next = list[(idx + 1 + list.length) % list.length]
    if (next) selectedQuestionId.value = next.id
  } else if (e.key === 'ArrowLeft') {
    const prev = list[(idx - 1 + list.length) % list.length]
    if (prev) selectedQuestionId.value = prev.id
  }
}

const rawTaskParam = computed(() => String(route.params.id || 'latest'))
const taskId = computed(() => {
  const n = Number(rawTaskParam.value)
  return Number.isFinite(n) && n > 0 ? n : null
})
const emptyNoTasks = ref(false)
/* 后端不可用时不能显示成「暂无试卷」——那是空态文案，会把用户往「去上传试卷」的错误方向引导。
   这里单独留一份持久的失败态，并给一个就地重试入口。 */
const { error: loadError, capture: captureLoadError, clear: clearLoadError } = useLoadError('加载试卷解析结果失败')

const filteredQuestions = computed(() => {
  if (filterMode.value === 'wrong') return questions.value.filter((q) => q.markType === 'wrong' || q.markType === 'half')
  if (filterMode.value === 'review') return questions.value.filter((q) => q.needsReview || q.isReviewed)
  return questions.value
})

const selectedQuestion = computed(
  () => questions.value.find((q) => q.id === selectedQuestionId.value) || questions.value[0] || null
)
const visibleKnowledgePoints = computed(() =>
  (selectedQuestion.value?.knowledgePoints || []).filter(
    (kp) => kp.kpName && !/^[a-z0-9_.:-]+$/i.test(kp.kpName.trim())
  )
)

const selectedAnalysis = computed(() => {
  if (!selectedQuestion.value || !analysis.value) return null
  return analysis.value.questionAnalyses.find((a) => a.questionId === selectedQuestion.value?.id) || null
})

// 结论回原卷：选中哪一题，左侧卷面就翻到那一题所在的页
const activePage = computed(() => {
  const pages = task.value?.pages ?? []
  if (!pages.length) return null
  const pageNo = selectedQuestion.value?.pageNo
  return pages.find((p) => p.pageNo === pageNo) || pages[0]
})

const selectedVariants = computed(() => {
  if (!selectedQuestion.value) return []
  return variants.value.filter((v) => v.questionId === selectedQuestion.value?.id)
})

const scoreSummary = computed(() => {
  // 只统计已批改（score 非空）的题目；全卷未批改时得分显示「未批改」而不是 0 / 总分
  const graded = questions.value.filter((q) => q.score != null)
  const earned = graded.reduce((s, q) => s + (q.score ?? 0), 0)
  const full = graded.reduce((s, q) => s + q.fullScore, 0)
  const wrongCnt = questions.value.filter((q) => q.markType === 'wrong' || q.markType === 'half').length
  return { earned, full, wrongCnt, hasGraded: graded.length > 0 }
})

const isTaskRunning = computed(() =>
  Boolean(task.value && ['CREATED', 'QUEUED', 'PARSING', 'RETRIEVING', 'GENERATING'].includes(task.value.status))
)
const isTaskFailed = computed(() => task.value?.status === 'FAILED')

function stopTaskPolling() {
  if (statusPollTimer !== null) {
    window.clearInterval(statusPollTimer)
    statusPollTimer = null
  }
}

function startTaskPolling(id: number) {
  stopTaskPolling()
  statusPollTimer = window.setInterval(async () => {
    if (route.name !== 'task-detail' || task.value?.id !== id) {
      stopTaskPolling()
      return
    }
    try {
      const latest = await api.getTask(id)
      task.value = latest
      if (['SUCCEEDED', 'PARTIAL', 'FAILED'].includes(latest.status)) {
        stopTaskPolling()
        await loadAll()
      }
    } catch {
      // transient poll error ignored; keep polling while active
    }
  }, 2500)
}

async function handleRetryFailedTask() {
  if (!task.value) return
  retryingTask.value = true
  try {
    await api.retryTask(task.value.id)
    task.value = {
      ...task.value,
      status: 'QUEUED',
      stage: 'QUEUED',
      progress: 5,
      errorMsg: null
    }
    toast.success(`任务 ${task.value.taskNo} 已重新入队解析`)
    startTaskPolling(task.value.id)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '重试失败')
  } finally {
    retryingTask.value = false
  }
}

function variantTierLabel(difficulty?: number): string {
  const d = typeof difficulty === 'number' ? difficulty : 1.0
  if (d < 0.9) return '基础复现'
  if (d <= 1.05) return '条件逆向'
  return '易错防坑'
}

async function resolveFallbackTaskId(): Promise<number | null> {
  try {
    const scoped = await api.listTasks(undefined, subjectStore.activeSubject)
    const preferredScoped = scoped.find((t) => t.status === 'SUCCEEDED') || scoped[0]
    if (preferredScoped) return preferredScoped.id
    const list = await api.listTasks()
    const preferred = list.find((t) => t.status === 'SUCCEEDED') || list[0]
    return preferred ? preferred.id : null
  } catch (err) {
    /* 接口挂了 ≠ 没有任务。原来这里直接吞掉错误返回 null，
       外层只能走「暂无试卷」分支 —— 后端一挂就把故障显示成空态，
       还引导用户「去上传试卷」，方向完全错了。这里把失败态记下来。 */
    captureLoadError(err, '加载试卷列表失败')
    return null
  }
}

let loadSeq = 0
let isUnmounted = false

async function loadAll() {
  if (route.name !== 'task-detail') return
  const seq = ++loadSeq
  stopTaskPolling()
  loading.value = true
  emptyNoTasks.value = false
  clearLoadError()
  try {
    let resolvedId = taskId.value
    if (!resolvedId) {
      const param = rawTaskParam.value.trim()
      if (param && param.toLowerCase() !== 'latest') {
        try {
          const allTasks = await api.listTasks()
          if (seq !== loadSeq || isUnmounted) return
          const matched = allTasks.find((item) => item.taskNo.toLowerCase() === param.toLowerCase())
          if (matched) {
            if (route.name !== 'task-detail') return
            await router.replace(`/task/${matched.id}`)
            return
          }
        } catch {
          // 列表查询失败时继续走兜底
        }
      }
      resolvedId = await resolveFallbackTaskId()
      if (seq !== loadSeq || isUnmounted) return
      if (!resolvedId) {
        emptyNoTasks.value = true
        task.value = null
        return
      }
      if (route.name !== 'task-detail') return
      await router.replace(`/task/${resolvedId}`)
      return
    }

    if (task.value && task.value.id !== resolvedId) {
      task.value = null
      questions.value = []
      analysis.value = null
      variants.value = []
      selectedQuestionId.value = null
    }

    let t: ParseTaskItem
    try {
      t = await api.getTask(resolvedId)
      if (seq !== loadSeq || isUnmounted) return
    } catch (firstErr) {
      if (seq !== loadSeq || isUnmounted) return
      task.value = null
      questions.value = []
      analysis.value = null
      variants.value = []
      selectedQuestionId.value = null
      captureLoadError(firstErr, '任务不存在或无权访问')
      return
    }

    if (hydrateOwnerTaskId !== resolvedId) {
      clearBlobUrls()
      hydrateOwnerTaskId = resolvedId
    }

    if (['CREATED', 'QUEUED', 'PARSING', 'RETRIEVING', 'GENERATING'].includes(t.status)) {
      task.value = t
      questions.value = []
      analysis.value = null
      variants.value = []
      startTaskPolling(resolvedId)
      return
    }

    if (t.status === 'FAILED') {
      task.value = t
      questions.value = []
      analysis.value = null
      variants.value = []
      return
    }

    const [qs, an, vs] = await Promise.all([
      api.getTaskQuestions(resolvedId),
      api.getTaskAnalysis(resolvedId),
      api.getTaskVariants(resolvedId)
    ])
    if (seq !== loadSeq || isUnmounted) return
    task.value = t
    questions.value = qs
    analysis.value = an
    variants.value = vs
    void hydrateServerPageImages(t)
    // 默认聚焦首道错题，直奔核心归因体验；带 ?q= 参数时优先落到指定题
    const wantedV = Number(route.query.v || 0)
    const matchedVariant = Number.isFinite(wantedV) && wantedV > 0
      ? vs.find((v) => v.id === wantedV)
      : undefined
    const wantedQ = String(route.query.q || '')
    const byQuery = wantedQ
      ? qs.find((q) => String(q.id) === wantedQ || q.qid === wantedQ)
      : (matchedVariant ? qs.find((q) => q.id === matchedVariant.questionId) : undefined)
    const firstWrong = qs.find((q) => q.markType === 'wrong') ?? qs.find((q) => q.markType === 'half')
    selectedQuestionId.value = byQuery?.id ?? firstWrong?.id ?? qs[0]?.id ?? null
    if (matchedVariant) {
      activeTab.value = 'variants'
      revealedVariants.value[matchedVariant.id] = true
    }
    if (byQuery || matchedVariant) {
      await nextTick()
      document.querySelector('.viewer-shell')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  } catch (err) {
    if (seq !== loadSeq || isUnmounted) return
    captureLoadError(err, '加载试卷解析结果失败')
    toast.error(err instanceof Error ? err.message : '加载试卷解析结果失败')
  } finally {
    if (seq === loadSeq && !isUnmounted) {
      loading.value = false
    }
  }
}

function openCitation(code: string, sim?: number) {
  activeChunkCode.value = code
  activeSupportSim.value = sim ?? null
  citationOpen.value = true
}

function onQuestionSaved(updated: QuestionItem) {
  const idx = questions.value.findIndex((q) => q.id === updated.id)
  if (idx >= 0) questions.value[idx] = updated
}

async function handleReanalyze() {
  if (!task.value) return
  reanalyzing.value = true
  try {
    const id = task.value.id
    await api.reanalyzeTask(id)
    reanalyzeGlow.value = true
    toast.success('已按校对后文本重新提交归因（跳过重复识别，极速重算）')
    const deadline = Date.now() + 30000
    while (Date.now() < deadline) {
      await new Promise((resolve) => window.setTimeout(resolve, 1400))
      if (isUnmounted || task.value?.id !== id) return
      const latest = await api.getTask(id)
      if (isUnmounted || task.value?.id !== id) return
      if (latest.status === 'SUCCEEDED' || latest.status === 'PARTIAL' || latest.status === 'FAILED') {
        break
      }
    }
    if (!isUnmounted && task.value?.id === id) {
      await loadAll()
    }
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '重跑失败')
  } finally {
    reanalyzing.value = false
  }
}

function onQuestionSavedAndReanalyze(updated: QuestionItem) {
  onQuestionSaved(updated)
  void handleReanalyze()
}

function reviewReasonBadge(q: QuestionItem): string {
  if (q.reviewReason === 'vlm_conflict') return 'OCR / VLM 冲突 · 建议双候选校对'
  if (q.reviewReason === 'vlm_formula_conflict') return '公式优先采纳 VLM · 建议确认'
  if (q.reviewReason === 'vlm_failed') return '视觉复核异常 · 建议校对'
  return `置信度 ${(q.ocrConfidence * 100).toFixed(0)}% · 建议校对`
}

async function handleExportMarkdown() {
  if (!task.value || exportingMd.value) return
  exportingMd.value = true
  try {
    const md = await api.exportTaskMarkdown(task.value.id)
    triggerMarkdownDownload(`${task.value.taskNo}-错题归因笔记.md`, md)
    toast.success('Markdown 错题与知识卡片包已导出（兼容 Obsidian / Notion）')
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '导出失败')
  } finally {
    exportingMd.value = false
  }
}

async function handleExportObsidianVault() {
  if (!task.value) return
  exportingVault.value = true
  try {
    const blob = await api.downloadObsidianVault(task.value.subject, task.value.id)
    triggerBlobDownload(`${task.value.taskNo}-Obsidian-Vault.zip`, blob)
    toast.success('已导出本卷 Obsidian 双链知识库包（含 MOC / 错题原子卡 / 先修星图）')
  } catch (err) {
    toast.error(err instanceof Error ? err.message : 'Obsidian Vault 导出失败')
  } finally {
    exportingVault.value = false
  }
}

async function loadSocraticHistory(questionId: number | null) {
  if (!questionId) return
  try {
    const hist = await api.getSocraticHistory(questionId)
    if (hist.length) {
      socraticHistory.value = { ...socraticHistory.value, [questionId]: hist }
    }
  } catch {
    // ignore
  }
}

async function handleClearSocratic() {
  if (!selectedQuestion.value) return
  const qid = selectedQuestion.value.id
  try {
    await api.clearSocraticHistory(qid)
    socraticHistory.value = { ...socraticHistory.value, [qid]: [] }
    socraticStep.value = 1
    toast.success('已清空本题苏格拉底多轮记录，可重新独立思考')
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '清空失败')
  }
}

async function handleSocraticRequest(step: 1 | 2 | 3) {
  if (!selectedQuestion.value || socraticLoading.value) return
  socraticStep.value = step
  socraticLoading.value = true
  const qid = selectedQuestion.value.id
  const thought = socraticThought.value.trim()
  try {
    const hint = await api.requestSocraticHint(qid, step, thought)
    const prev = socraticHistory.value[qid] || []
    const nextList: SocraticHintResponse[] = [...prev]
    if (thought) {
      nextList.push({
        role: 'user',
        step,
        stepTitle: '我的思路',
        guide: thought,
        question: '',
        focusPoint: '',
        citations: [],
        spoilerFree: true,
        model: 'user'
      })
    }
    nextList.push({ ...hint, role: 'assistant' })
    socraticHistory.value = { ...socraticHistory.value, [qid]: nextList }
    if (selectedQuestion.value?.id === qid) {
      socraticThought.value = ''
    }
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '获取苏格拉底启发引导失败')
  } finally {
    socraticLoading.value = false
  }
}

async function handleVariantPractice(variantId: number, result: 'correct' | 'wrong') {
  practicingVariantId.value = variantId
  try {
    const res = await api.practiceVariant(variantId, result)
    variantPracticeState.value = { ...variantPracticeState.value, [variantId]: res }
    toast.success(res.message)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '提交变式微测验失败')
  } finally {
    practicingVariantId.value = null
  }
}

async function handleVariantAiGrade(variantId: number) {
  const ans = (variantAnswers.value[variantId] || '').trim()
  if (!ans) {
    toast.warning('请先写下你的解题过程或答案，再提交 AI 批改')
    return
  }
  practicingVariantId.value = variantId
  try {
    const res = await api.practiceVariant(variantId, { userAnswer: ans })
    variantPracticeState.value = { ...variantPracticeState.value, [variantId]: res }
    revealedVariants.value[variantId] = true
    toast.success(res.message)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : 'AI 变式批改失败')
  } finally {
    practicingVariantId.value = null
  }
}

function markBadge(mark: QuestionItem['markType']): { label: string; cls: string } {
  if (mark === 'correct') return { label: '正确', cls: 'pill-badge--jade' }
  if (mark === 'wrong') return { label: '红笔判错', cls: 'pill-badge--vermilion' }
  if (mark === 'half') return { label: '部分得分', cls: 'pill-badge--amber' }
  return { label: '未批改', cls: 'pill-badge--muted' }
}

watch(rawTaskParam, () => {
  if (route.name === 'task-detail') void loadAll()
})
watch(selectedQuestionId, (qid) => {
  if (qid && route.name === 'task-detail') loadSocraticHistory(qid)
})
onMounted(() => {
  loadAll()
  window.addEventListener('keydown', handleKeyNav)
})
onActivated(() => {
  window.addEventListener('keydown', handleKeyNav)
})
onDeactivated(() => {
  stopTaskPolling()
  window.removeEventListener('keydown', handleKeyNav)
})
onBeforeUnmount(() => {
  isUnmounted = true
  stopTaskPolling()
  releaseViewport()
  hydrateOwnerTaskId = null
  clearBlobUrls()
  window.removeEventListener('keydown', handleKeyNav)
})

function switchQuestionByOffset(delta: -1 | 1) {
  const list = filteredQuestions.value
  if (!list.length) return
  const idx = list.findIndex((q) => q.id === selectedQuestion.value?.id)
  const base = idx >= 0 ? idx : 0
  const next = list[(base + delta + list.length) % list.length]
  if (next) {
    triggerHaptic('light')
    selectedQuestionId.value = next.id
  }
}

async function handleShareQuestion() {
  if (!selectedQuestion.value) return
  triggerHaptic('light')
  const q = selectedQuestion.value
  const advice = selectedAnalysis.value?.diagnosticAdvice || ''
  const text = [`第 ${q.qid} 题：${q.stem}`, advice ? `归因：${advice}` : ''].filter(Boolean).join('\n')
  const outcome = await shareStudySummary({ title: `知阅启思 · ${task.value?.fileName || '错题诊断'}`, text })
  if (outcome === 'shared') {
    triggerHaptic('success')
    toast.success('已调起系统分享')
  } else if (outcome === 'copied') {
    triggerHaptic('success')
    toast.success('题目与归因摘要已复制到剪贴板')
  }
}

useSwipe(mobileSwipeEl, {
  threshold: 48,
  onSwipeEnd(_e, dir) {
    if (!isMobile.value) return
    if (dir === 'left') switchQuestionByOffset(1)
    else if (dir === 'right') switchQuestionByOffset(-1)
  }
})
</script>

<template>
  <OpticalClickSpark>
  <div class="page-container is-fill task-page" v-loading="loading">
    <div class="td-atmo" aria-hidden="true" />
    <!-- 失败态：接口异常时不能落到下面的「暂无试卷」空态里 -->
    <div v-if="!loading && loadError" class="paper-card" style="padding: 24px">
      <LoadErrorState
        :message="loadError"
        title="试卷归因数据没能加载出来"
        retry-label="重新加载"
        @retry="loadAll()"
      />
    </div>
    <div v-if="!loading && emptyNoTasks && !loadError" class="paper-card" style="padding: 48px 24px; text-align: center">
      <div style="font-family: var(--font-serif); font-size: 18px; font-weight: 600; color: var(--ink-primary)">
        当前账号暂无已完成解析的试卷
      </div>
      <p style="margin: 8px 0 18px; font-size: 13px; color: var(--ink-secondary)">
        请先上传一张课程试卷图片或 PDF，系统将自动完成透视矫正、页眉脱敏与双校验归因。
      </p>
      <el-button type="primary" @click="router.push('/upload')">前往上传试卷</el-button>
    </div>

    <header v-if="task && !isMobile" class="page-header task-header td-masthead">
      <div class="task-header__main">
        <div class="telemetry-tag num-tabular">
          试卷归因 · {{ task.subjectName || subjectStore.getSubjectName(task.subject) }}
        </div>
        <h1 class="page-header__title td-title">{{ task.fileName }}</h1>
        <p v-if="analysis?.summary" class="page-header__subtitle td-summary-clamp" :title="analysis.summary">{{ analysis.summary }}</p>
      </div>
      <div class="header-actions">
        <el-button v-if="!isTaskRunning && !isTaskFailed" size="small" :loading="reanalyzing" @click="handleReanalyze">
          <RefreshCw :size="13" style="margin-right: 5px" />免 OCR 重新归因
        </el-button>
        <template v-if="!isMobile && !isTaskRunning && !isTaskFailed">
          <el-button
            size="small"
            :type="scratchpadOpen ? 'primary' : undefined"
            @click="scratchpadOpen = !scratchpadOpen"
          >
            <PenTool :size="13" style="margin-right: 5px" />草稿演算板
          </el-button>
          <el-button size="small" :loading="exportingMd" @click="handleExportMarkdown">
            <Download :size="13" style="margin-right: 5px" />导出 MD
          </el-button>
          <el-button size="small" :loading="exportingVault" @click="handleExportObsidianVault">
            <FolderTree :size="13" style="margin-right: 5px" />导出双链笔记包
          </el-button>
          <el-button size="small" type="primary" @click="router.push(`/report/${task.id}`)">
            <Printer :size="13" style="margin-right: 5px" />打印级 PDF 报告
          </el-button>
        </template>
      </div>
    </header>

    <div v-else-if="task && isMobile" class="m-task-head no-print">
      <div class="m-task-head__info">
        <span class="m-task-head__tag">{{ task.subjectName || subjectStore.getSubjectName(task.subject) }}</span>
        <h1 class="m-task-head__title">{{ task.fileName }}</h1>
      </div>
      <el-button v-if="!isTaskRunning && !isTaskFailed" size="small" :loading="reanalyzing" @click="handleReanalyze">
        <RefreshCw :size="12" style="margin-right: 4px" />重算归因
      </el-button>
    </div>

    <!-- 解析进行中状态卡（阻止 /task/:id 出现整页空白） -->
    <section v-if="task && isTaskRunning" class="paper-card optical-frame task-state-card">
      <div class="task-state-card__head">
        <div>
          <div class="telemetry-tag num-tabular">{{ formatTaskStatus(task.status) }}</div>
          <h2 class="task-state-card__title">正在后台执行图像脱敏、OCR 切题与双校验归因</h2>
        </div>
        <strong class="task-state-card__pct num-tabular">{{ task.progress }}%</strong>
      </div>
      <el-progress :percentage="task.progress" :stroke-width="8" />
      <p class="task-state-card__desc">
        当前阶段：{{ task.stage || formatTaskStatus(task.status) }}。页面每隔 2.5 秒自动刷新进度，完成后将自动展示完整归因工作台。
      </p>
      <div class="task-state-card__ops">
        <el-button @click="router.push('/upload')">返回上传页</el-button>
        <el-button type="primary" plain @click="router.push('/history')">查看历史台账</el-button>
      </div>
    </section>

    <!-- 解析失败状态卡 -->
    <section v-else-if="task && isTaskFailed" class="paper-card optical-frame task-state-card task-state-card--error">
      <div class="task-state-card__head">
        <div>
          <div class="telemetry-tag num-tabular">解析失败</div>
          <h2 class="task-state-card__title">试卷解析失败</h2>
        </div>
        <AlertTriangle :size="22" color="#fb7185" />
      </div>
      <p class="task-state-card__err">
        失败原因：{{ task.errorMsg || '解析服务暂时不可用或图像识别超时，请重试。' }}
      </p>
      <p class="task-state-card__desc">
        文件名：{{ task.fileName }} · 已自动重试次数：{{ task.retryCount ?? 0 }}
      </p>
      <div class="task-state-card__ops">
        <el-button type="primary" :loading="retryingTask" @click="handleRetryFailedTask">
          <RefreshCw :size="14" style="margin-right: 5px" />重试解析
        </el-button>
        <el-button @click="router.push('/upload')">重新上传试卷</el-button>
        <el-button plain @click="router.push('/history')">返回历史台账</el-button>
      </div>
    </section>

    <!-- 紧凑单行光学遥测条（无外框，释放 ~90px 纵向阅卷空间） -->
    <section v-if="analysis && !isTaskRunning && !isTaskFailed && !isMobile" class="metrics-bar td-telemetry-strip num-tabular">
      <div class="metric-cell">
        <span class="metric-label">卷面得分</span>
        <strong class="metric-val">{{ scoreSummary.hasGraded ? `${scoreSummary.earned} / ${scoreSummary.full}` : '未批改' }}</strong>
      </div>
      <div class="metric-cell">
        <span class="metric-label">错题 / 半对</span>
        <strong class="metric-val metric-val--red">{{ scoreSummary.wrongCnt }} / {{ questions.length }} 题</strong>
      </div>
      <div class="metric-cell">
        <span class="metric-label">低置信视觉复核</span>
        <strong class="metric-val">{{ (analysis.vlmTriggerRate * 100).toFixed(1) }}%</strong>
      </div>
      <div class="metric-cell">
        <span class="metric-label">知识依据闭合度</span>
        <strong class="metric-val metric-val--jade">{{ ((1 - analysis.citationViolationRate) * 100).toFixed(1) }}% 闭合</strong>
      </div>
      <div class="metric-cell">
        <span class="metric-label">低置信转校对率</span>
        <strong class="metric-val">{{ (analysis.refusalRate * 100).toFixed(1) }}%</strong>
      </div>
    </section>

    <!-- 核心可拖拽双栏工作台（桌面端；手机端切换下方的滑动单卡 + 底部校对抽屉） -->
    <Splitpanes v-if="task && !isTaskRunning && !isTaskFailed && !isMobile" class="workbench-split fill-grow">
      <Pane :size="47" :min-size="32" class="split-col">
        <ImageBboxViewer
          v-if="activePage"
          :page="activePage"
          :questions="questions"
          :selected-question-id="selectedQuestionId"
          :loading="pageImagesLoading"
          @select-question="(id) => (selectedQuestionId = id)"
        />
      </Pane>

      <Pane :size="53" :min-size="38" class="split-col right-col">
        <div class="q-strip-card td-darkroom-strip">
          <div class="q-strip-head">
            <div class="filter-pills">
              <button type="button" :class="{ active: filterMode === 'all' }" @click="filterMode = 'all'">
                全部 ({{ questions.length }})
              </button>
              <button type="button" :class="{ active: filterMode === 'wrong' }" @click="filterMode = 'wrong'">
                错题 / 半对 ({{ scoreSummary.wrongCnt }})
              </button>
              <button type="button" :class="{ active: filterMode === 'review' }" @click="filterMode = 'review'">
                低置信 / 已校对
              </button>
            </div>
            <span class="strip-hint">点击题框或按 ← / → 切题</span>
          </div>

          <div v-auto-animate class="q-num-grid">
            <button
              v-for="q in filteredQuestions"
              :key="q.id"
              type="button"
              class="q-chip num-tabular"
              :class="[
                `q-chip--${q.markType}`,
                { active: q.id === selectedQuestion?.id, review: q.needsReview }
              ]"
              :data-spark="q.markType === 'wrong' ? 'vermilion' : undefined"
              @click="selectedQuestionId = q.id"
            >
              <span>Q{{ q.qid }}</span>
              <span v-if="q.needsReview" class="review-dot" title="低置信待人工校对" />
            </button>
          </div>
        </div>

        <!-- 当前选中题目详情与深度归因 -->
        <div v-if="selectedQuestion" class="detail-card td-darkroom-pane">
          <div class="detail-head">
            <div class="detail-badges">
              <span class="q-index-tag num-tabular">第 {{ selectedQuestion.qid }} 题</span>
              <span
                :class="selectedQuestion.markType === 'wrong' ? 'red-stamp' : ['pill-badge', markBadge(selectedQuestion.markType).cls]"
              >
                {{ markBadge(selectedQuestion.markType).label }} · {{ selectedQuestion.score != null ? `${selectedQuestion.score}/${selectedQuestion.fullScore}分` : `满分 ${selectedQuestion.fullScore} 分` }}
              </span>
              <span v-if="selectedQuestion.needsReview" class="pill-badge pill-badge--amber">
                <AlertTriangle :size="12" />{{ reviewReasonBadge(selectedQuestion) }}
              </span>
              <span v-else-if="selectedQuestion.isReviewed" class="pill-badge pill-badge--jade">已人工校对</span>
            </div>
            <div class="detail-ops">
              <el-button size="small" :disabled="Boolean(enqueuedIds[selectedQuestion.id])" @click="handleEnqueueReview">
                <Clock3 :size="13" style="margin-right: 4px" />{{ enqueuedIds[selectedQuestion.id] ? '已入复习队列' : '加入 FSRS 复习' }}
              </el-button>
              <el-button size="small" @click="reviewOpen = true">
                <Edit3 :size="13" style="margin-right: 4px" />人工校对
              </el-button>
            </div>
          </div>

          <div v-if="selectedQuestion.needsReview" class="review-alert-bar">
            <div class="review-alert-text">
              <AlertTriangle :size="14" />
              <span v-if="selectedQuestion.vlmCandidateStem || selectedQuestion.vlmCandidateAnswer">
                检测到本地 OCR 与视觉模型存在分歧，已保留双版本供人工仲裁与编辑。
              </span>
              <span v-else>
                该题识别置信度偏低，建议对照原卷核对题干、作答与批改状态。
              </span>
            </div>
            <el-button size="small" type="warning" plain @click="reviewOpen = true">
              {{ selectedQuestion.vlmCandidateStem || selectedQuestion.vlmCandidateAnswer ? '进入双候选校对' : '立即校对' }}
            </el-button>
          </div>

          <div class="stem-box">
            <MathText :content="selectedQuestion.stem" block />
            <div v-if="selectedQuestion.options?.length" class="options-grid">
              <div v-for="(opt, i) in selectedQuestion.options" :key="i" class="opt-item">
                <MathText :content="opt" />
              </div>
            </div>
          </div>

          <div class="student-answer">
            <span class="ans-label">原卷作答：</span>
            <MathText v-if="selectedQuestion.answerText && selectedQuestion.answerText.trim()" :content="selectedQuestion.answerText" />
            <span v-else class="ans-empty">未检出作答（可点击右上角「人工校对」补录）</span>
          </div>

          <div v-if="visibleKnowledgePoints.length" class="kp-row">
            <button
              v-for="kp in visibleKnowledgePoints"
              :key="kp.kpCode"
              type="button"
              class="kp-tag kp-tag--link"
              :title="`前往知识库查看「${kp.kpName}」卡片与先修链`"
              @click="router.push({ path: '/knowledge', query: { kp: kp.kpCode, subject: task.subject } })"
            >
              {{ kp.kpName }} <span aria-hidden="true">↗</span>
            </button>
          </div>

          <!-- 诊断四标签：GlassTabs 液态透镜切换 + 平滑过渡 -->
          <div class="sub-tabs-glass">
            <GlassTabs
              :model-value="activeTab"
              :options="detailTabOptions"
              size="sm"
              @update:model-value="(v) => (activeTab = v as typeof activeTab)"
            />
          </div>

          <Transition name="tab-slide" mode="out-in">
          <!-- Tab 1: 归因与引用角标（集成 9 色荧光笔划词标注） -->
          <div v-if="activeTab === 'diagnosis'" key="diagnosis" class="tab-panel">
            <template v-if="selectedAnalysis">
              <div v-if="selectedAnalysis.isRefused" class="diag-banner">
                <span class="red-stamp">证据不足 · 已拒答</span>
                <span class="sim-chip num-tabular">
                  最低语义支撑 {{ selectedAnalysis.minSupportSim.toFixed(3) }} · 未通过引用闭合门控，请补充资料或人工校对
                </span>
              </div>
              <div v-else class="diag-banner">
                <span v-if="selectedAnalysis.errorType" class="red-stamp">{{ selectedAnalysis.errorType }}</span>
                <span class="sim-chip num-tabular">
                  语义支撑下界 {{ selectedAnalysis.minSupportSim.toFixed(3) }} · 引用 100% 闭合 · 划选文字可荧光标色
                </span>
              </div>
              <NotesHighlighter :key="selectedQuestion.id">
                <div
                  v-if="
                    selectedAnalysis.diagnosticAdvice &&
                    !selectedAnalysis.claims.some((c) => c.text.trim() === selectedAnalysis!.diagnosticAdvice.trim())
                  "
                  class="advice-box"
                >
                  <MathText :content="selectedAnalysis.diagnosticAdvice" block />
                </div>
                <div class="claims-list">
                  <div v-for="(c, idx) in selectedAnalysis.claims" :key="c.claimId" class="claim-item">
                    <div class="claim-no num-tabular">0{{ idx + 1 }}</div>
                    <div class="claim-content">
                      <MathText :content="c.text" />
                      <div class="claim-refs">
                        <button
                          v-for="code in c.chunkCodes"
                          :key="code"
                          type="button"
                          class="cite-btn"
                          @click="openCitation(code, c.supportSim)"
                        >
                          <BookOpen :size="12" />[{{ code }}] 查看课标原文 · sim {{ c.supportSim.toFixed(2) }}
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              </NotesHighlighter>
            </template>
            <div v-else class="correct-placeholder">
              本题作答正确，无需错题归因。点击其他标红错题可查看双校验溯源与先修根因链。
            </div>
          </div>

          <!-- Tab 2: 先修链根因有向图 -->
          <div v-else-if="activeTab === 'graph'" key="graph" class="tab-panel">
            <PrerequisiteGraph
              v-if="selectedAnalysis && selectedAnalysis.rootCauseChain.length"
              :nodes="selectedAnalysis.rootCauseChain"
              :edges="selectedAnalysis.rootCauseEdges"
              @navigate-kp="(code) => router.push({ path: '/knowledge', query: { kp: code, subject: task?.subject || subjectStore.activeSubject } })"
            />
            <div v-else class="correct-placeholder">本题无上游薄弱根因告警。</div>
          </div>

          <!-- Tab 3: 同考点变式题 + 交互式微测验掌握度回流 -->
          <div v-else-if="activeTab === 'variants'" key="variants" class="tab-panel">
            <div v-if="selectedVariants.length" v-auto-animate class="variants-list">
              <div v-for="v in selectedVariants" :key="v.id" class="variant-card">
                <div class="variant-head">
                  <div style="display: flex; align-items: center; gap: 6px; flex-wrap: wrap">
                    <span class="pill-badge pill-badge--indigo">{{ v.kpName }}</span>
                    <span class="pill-badge pill-badge--jade">{{ variantTierLabel(v.difficulty) }}</span>
                  </div>
                  <span class="num-tabular diff-tag">难度系数 {{ v.difficulty.toFixed(2) }}</span>
                </div>
                <MathText :content="v.stem" block />
                <div class="variant-answer-box">
                  <textarea
                    v-model="variantAnswers[v.id]"
                    rows="2"
                    class="variant-textarea"
                    placeholder="输入你的解题步骤或核心答案，点击「提交 AI 批改」自动给分并更新掌握度..."
                  ></textarea>
                  <div class="variant-toggle">
                    <button
                      type="button"
                      class="reveal-btn"
                      @click="revealedVariants[v.id] = !revealedVariants[v.id]"
                    >
                      {{ revealedVariants[v.id] ? '收起参考答案' : '展开参考解析' }}
                    </button>
                    <el-button
                      size="small"
                      type="primary"
                      :loading="practicingVariantId === v.id"
                      @click="handleVariantAiGrade(v.id)"
                    >
                      <Send :size="12" style="margin-right: 4px" />提交 AI 批改
                    </el-button>
                  </div>
                </div>
                <div v-if="variantPracticeState[v.id]" class="quiz-feedback num-tabular">
                  <div>
                    <strong>{{ variantPracticeState[v.id].score != null ? `AI 批改 ${variantPracticeState[v.id].score} 分 · ` : '' }}</strong>
                    {{ variantPracticeState[v.id].message }}
                    <span v-if="variantPracticeState[v.id].masteryBefore != null">
                      （掌握度 {{ Math.round((variantPracticeState[v.id].masteryBefore || 0) * 100) }}% →
                      <strong>{{ Math.round(variantPracticeState[v.id].masteryAfter * 100) }}%</strong>）
                    </span>
                  </div>
                  <div v-if="variantPracticeState[v.id].errorStep" style="margin-top: 4px; color: var(--ink-secondary)">
                    步骤定位：{{ variantPracticeState[v.id].errorStep }}
                  </div>
                  <div v-if="variantPracticeState[v.id].feedback" style="margin-top: 2px; color: var(--ink-muted)">
                    {{ variantPracticeState[v.id].feedback }}
                  </div>
                </div>
                <div v-if="revealedVariants[v.id]" class="variant-solution">
                  <div><strong>参考答案：</strong><MathText :content="v.answer" /></div>
                  <div style="margin-top: 6px"><strong>解析：</strong><MathText :content="v.explanation" /></div>
                  <div class="micro-quiz-bar">
                    <span class="micro-quiz-label">快捷口算自评：</span>
                    <button
                      type="button"
                      class="quiz-btn quiz-btn--ok"
                      :disabled="practicingVariantId === v.id"
                      @click="handleVariantPractice(v.id, 'correct')"
                    >
                      <CheckCircle2 :size="13" />我做对了 · 巩固掌握度
                    </button>
                    <button
                      type="button"
                      class="quiz-btn quiz-btn--warn"
                      :disabled="practicingVariantId === v.id"
                      @click="handleVariantPractice(v.id, 'wrong')"
                    >
                      <XCircle :size="13" />仍卡壳 · 标记加强
                    </button>
                  </div>
                </div>
              </div>
            </div>
            <div v-else class="correct-placeholder">该题暂无关联变式题（选中错题可进行同考点变式微测验巩固）。</div>
          </div>

          <!-- Tab 4: 苏格拉底式三阶 AI 启发导师（严禁提前剧透答案） -->
          <div v-else key="socratic" class="tab-panel socratic-panel">
            <div class="socratic-intro">
              <div>
                <div class="socratic-title">苏格拉底多轮启发导师 · 持久化上下文防剧透</div>
                <p class="socratic-sub">记住你的每一轮思考，按「审题定位 → 方法破冰 → 核对溯源」循序引导，刷新不丢失。</p>
              </div>
              <div style="display: flex; align-items: center; gap: 6px">
                <span class="pill-badge pill-badge--jade">多轮记忆</span>
                <button
                  v-if="selectedQuestion && (socraticHistory[selectedQuestion.id] || []).length"
                  type="button"
                  class="reveal-btn"
                  @click="handleClearSocratic"
                >
                  清空重练
                </button>
              </div>
            </div>

            <div class="socratic-steps">
              <button
                type="button"
                class="step-btn"
                :class="{ active: socraticStep === 1 }"
                :disabled="socraticLoading"
                @click="handleSocraticRequest(1)"
              >
                <span class="step-idx num-tabular">01</span>审题与前置定位
              </button>
              <button
                type="button"
                class="step-btn"
                :class="{ active: socraticStep === 2 }"
                :disabled="socraticLoading"
                @click="handleSocraticRequest(2)"
              >
                <span class="step-idx num-tabular">02</span>方法破冰脚手架
              </button>
              <button
                type="button"
                class="step-btn"
                :class="{ active: socraticStep === 3 }"
                :disabled="socraticLoading"
                @click="handleSocraticRequest(3)"
              >
                <span class="step-idx num-tabular">03</span>核对溯源拆解
              </button>
            </div>

            <div class="socratic-input-row">
              <input
                v-model="socraticThought"
                type="text"
                class="socratic-input"
                placeholder="写下你的第一步想法或卡壳点（可选），回车获取针对性启发..."
                @keydown.enter.prevent="!$event.isComposing && handleSocraticRequest(socraticStep)"
              />
              <el-button
                size="small"
                type="primary"
                :loading="socraticLoading"
                @click="handleSocraticRequest(socraticStep)"
              >
                <Send :size="13" style="margin-right: 4px" />获取启发
              </el-button>
            </div>

            <div
              v-if="selectedQuestion && (socraticHistory[selectedQuestion.id] || []).length"
              class="socratic-feed"
            >
              <div
                v-for="(item, idx) in socraticHistory[selectedQuestion.id]"
                :key="`${item.role || 'assistant'}-${item.step}-${idx}`"
                class="socratic-card"
                :class="{ 'socratic-card--user': item.role === 'user' }"
              >
                <template v-if="item.role === 'user'">
                  <div class="socratic-card__head">
                    <span class="socratic-step-tag">我的思考（第 {{ item.step }} 阶追问）</span>
                  </div>
                  <div class="socratic-guide">{{ item.guide }}</div>
                </template>
                <template v-else>
                  <div class="socratic-card__head">
                    <span class="socratic-step-tag num-tabular">第 {{ item.step }} 阶 · {{ item.stepTitle }}</span>
                    <span class="socratic-badge" :class="item.spoilerFree ? 'safe' : 'full'">
                      {{ item.spoilerFree ? '防剧透引导' : '完整溯源拆解' }}
                    </span>
                  </div>
                  <div class="socratic-guide">
                    <MathText :content="item.guide" block />
                  </div>
                  <div v-if="item.question" class="socratic-q">
                    <strong>追问思考：</strong><MathText :content="item.question" />
                  </div>
                  <div v-if="item.citations.length" class="claim-refs" style="margin-top: 8px">
                    <button
                      v-for="code in item.citations"
                      :key="code"
                      type="button"
                      class="cite-btn"
                      @click="openCitation(code, 0.9)"
                    >
                      <BookOpen :size="12" />[{{ code }}] 查看权威卡片
                    </button>
                  </div>
                </template>
              </div>
            </div>
            <div v-else class="correct-placeholder">
              点击上方「01 审题与前置定位」或在输入框写下你的思路，开启苏格拉底无剧透启发引导。
            </div>
          </div>
          </Transition>
        </div>
        <div v-else class="paper-card optical-frame zero-q-empty">
          <AlertTriangle :size="24" color="#f59e0b" />
          <h3>未从当前卷面识别出有效题目</h3>
          <p>可能是手写批注密集、图片光线不足或当前档位未能切分出题号。可核对左侧原卷影像，或尝试以下操作：</p>
          <div class="zero-q-empty__ops">
            <el-button type="primary" :loading="retryingTask" @click="handleRetryFailedTask">
              <RefreshCw :size="14" style="margin-right: 5px" />重试解析
            </el-button>
            <el-button @click="router.push('/knowledge?import=1')">按手写笔记导入</el-button>
            <el-button plain @click="router.push('/upload')">重新上传</el-button>
          </div>
        </div>
      </Pane>
    </Splitpanes>

    <!-- ======================== 移动端单列滑卡归因台（≤640px） ======================== -->
    <div v-if="task && !isTaskRunning && !isTaskFailed && isMobile" class="m-task">
      <div class="m-export-strip no-print">
        <button type="button" class="m-export-btn" :disabled="exportingMd" @click="handleExportMarkdown">
          <Download :size="13" />{{ exportingMd ? '导出中...' : '导出 MD' }}
        </button>
        <button type="button" class="m-export-btn" :disabled="exportingVault" @click="handleExportObsidianVault">
          <FolderTree :size="13" />{{ exportingVault ? '打包中...' : '双链笔记包' }}
        </button>
        <button type="button" class="m-export-btn m-export-btn--accent" @click="router.push(`/report/${task.id}`)">
          <Printer :size="13" />打印级 PDF
        </button>
      </div>
      <!-- 可折叠原卷预览条（点击放大全屏看原图/红笔标记） -->
      <section v-if="activePage" class="m-paper-bar">
        <button type="button" class="m-paper-toggle" @click="mobilePageExpanded = !mobilePageExpanded">
          <span>原卷影像（第 {{ activePage.pageNo }} 页）</span>
          <span class="m-paper-toggle__ops">
            <span class="m-score-inline num-tabular">{{ scoreSummary.hasGraded ? `${scoreSummary.earned}/${scoreSummary.full}分` : `${questions.length}题` }}</span>
            <component :is="mobilePageExpanded ? ChevronUp : ChevronDown" :size="16" />
          </span>
        </button>
        <div v-if="mobilePageExpanded" class="m-paper-thumb-wrap" @click="(activePage.processedImageUrl || activePage.rawImageUrl) && (mobileImageLightboxOpen = true)">
          <img
            v-if="activePage.processedImageUrl || activePage.rawImageUrl"
            :src="activePage.processedImageUrl || activePage.rawImageUrl"
            alt="原卷影像预览"
            class="m-paper-thumb"
          />
          <div v-else-if="pageImagesLoading" class="m-paper-placeholder">
            正在加载原卷扫描图…
          </div>
          <div v-else class="m-paper-placeholder">
            原卷影像暂不可用，请下拉刷新或返回重试
          </div>
          <span v-if="activePage.processedImageUrl || activePage.rawImageUrl" class="m-paper-zoom-tip"><Eye :size="13" />点击全屏查看原卷批注</span>
        </div>
      </section>

      <!-- 筛选与横向题目胶囊条 -->
      <div class="m-filter-row">
        <button type="button" class="m-filter-pill" :class="{ active: filterMode === 'all' }" @click="filterMode = 'all'">
          全部 {{ questions.length }}
        </button>
        <button type="button" class="m-filter-pill" :class="{ active: filterMode === 'wrong' }" @click="filterMode = 'wrong'">
          错/半 {{ scoreSummary.wrongCnt }}
        </button>
        <button type="button" class="m-filter-pill" :class="{ active: filterMode === 'review' }" @click="filterMode = 'review'">
          待校对
        </button>
      </div>

      <div class="m-q-strip">
        <button
          v-for="q in filteredQuestions"
          :key="q.id"
          type="button"
          class="q-chip num-tabular"
          :class="[`q-chip--${q.markType}`, { active: q.id === selectedQuestion?.id, review: q.needsReview }]"
          @click="selectedQuestionId = q.id"
        >
          <span>Q{{ q.qid }}</span>
          <span v-if="q.needsReview" class="review-dot" />
        </button>
      </div>

      <!-- 支持左右滑动切题的当前题卡 -->
      <div v-if="selectedQuestion" ref="mobileSwipeEl" class="m-q-card">
        <div class="m-q-head">
          <div class="detail-badges">
            <span class="q-index-tag num-tabular">第 {{ selectedQuestion.qid }} 题</span>
            <span :class="selectedQuestion.markType === 'wrong' ? 'red-stamp' : ['pill-badge', markBadge(selectedQuestion.markType).cls]">
              {{ markBadge(selectedQuestion.markType).label }}
            </span>
          </div>
          <span class="m-swipe-hint">左右滑动切题</span>
        </div>

        <div class="stem-box">
          <MathText :content="selectedQuestion.stem" block />
        </div>

        <div class="student-answer">
          <span class="ans-label">原卷作答：</span>
          <MathText v-if="selectedQuestion.answerText && selectedQuestion.answerText.trim()" :content="selectedQuestion.answerText" />
          <span v-else class="ans-empty">未检出作答（点击下方「人工校对」补录）</span>
        </div>

        <div class="m-q-ops">
          <button type="button" class="m-op-btn m-op-btn--primary" @click="reviewOpen = true">
            <Edit3 :size="14" />人工校对
          </button>
          <button
            type="button"
            class="m-op-btn"
            :disabled="Boolean(enqueuedIds[selectedQuestion.id])"
            @click="handleEnqueueReview"
          >
            <Clock3 :size="14" />{{ enqueuedIds[selectedQuestion.id] ? '已入复习' : '加入复习' }}
          </button>
          <button type="button" class="m-op-btn" @click="handleShareQuestion">
            <Share2 :size="14" />分享
          </button>
        </div>

        <div class="sub-tabs-glass">
          <GlassTabs
            :model-value="activeTab"
            :options="mobileDetailTabOptions"
            size="sm"
            @update:model-value="(v) => (activeTab = v as typeof activeTab)"
          />
        </div>

        <div v-if="activeTab === 'diagnosis'" class="tab-panel">
          <template v-if="selectedAnalysis">
            <div v-if="selectedAnalysis.isRefused" class="diag-banner">
              <span class="red-stamp">证据不足 · 已拒答</span>
              <span class="sim-chip num-tabular">支撑下界 {{ selectedAnalysis.minSupportSim.toFixed(2) }} · 请补充资料或人工校对</span>
            </div>
            <div v-else class="diag-banner">
              <span v-if="selectedAnalysis.errorType" class="red-stamp">{{ selectedAnalysis.errorType }}</span>
              <span class="sim-chip num-tabular">支撑下界 {{ selectedAnalysis.minSupportSim.toFixed(2) }}</span>
            </div>
            <div
              v-if="
                selectedAnalysis.diagnosticAdvice &&
                !selectedAnalysis.claims.some((c) => c.text.trim() === selectedAnalysis!.diagnosticAdvice.trim())
              "
              class="advice-box"
            >
              <MathText :content="selectedAnalysis.diagnosticAdvice" block />
            </div>
            <div v-if="selectedAnalysis.claims.length" class="claims-list">
              <div v-for="(c, idx) in selectedAnalysis.claims" :key="c.claimId" class="claim-item">
                <div class="claim-no num-tabular">0{{ idx + 1 }}</div>
                <div class="claim-content">
                  <MathText :content="c.text" />
                  <div class="claim-refs">
                    <button
                      v-for="code in c.chunkCodes"
                      :key="code"
                      type="button"
                      class="cite-btn"
                      @click="openCitation(code, c.supportSim)"
                    >
                      <BookOpen :size="12" />[{{ code }}] 核对原文 · sim {{ c.supportSim.toFixed(2) }}
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </template>
          <div v-else class="correct-placeholder">
            本题作答正确，无需错题归因。
          </div>
        </div>

        <div v-else-if="activeTab === 'graph'" class="tab-panel">
          <PrerequisiteGraph
            v-if="selectedAnalysis && selectedAnalysis.rootCauseChain.length"
            :nodes="selectedAnalysis.rootCauseChain"
            :edges="selectedAnalysis.rootCauseEdges"
            @navigate-kp="(code) => router.push({ path: '/knowledge', query: { kp: code, subject: task?.subject || subjectStore.activeSubject } })"
          />
          <div v-else class="correct-placeholder">本题无上游薄弱根因告警。</div>
        </div>

        <div v-else-if="activeTab === 'variants'" class="tab-panel">
          <div v-if="selectedVariants.length" class="variants-list">
            <div v-for="v in selectedVariants" :key="v.id" class="variant-card">
              <div class="variant-head">
                <span class="pill-badge pill-badge--indigo">{{ v.kpName }}</span>
                <span class="pill-badge pill-badge--jade">{{ variantTierLabel(v.difficulty) }}</span>
              </div>
              <MathText :content="v.stem" block />
              <button type="button" class="reveal-btn" @click="revealedVariants[v.id] = !revealedVariants[v.id]">
                {{ revealedVariants[v.id] ? '收起解析' : '查看解析' }}
              </button>
              <div v-if="revealedVariants[v.id]" class="variant-solution">
                <div><strong>参考答案：</strong><MathText :content="v.answer" /></div>
                <div style="margin-top: 6px"><strong>解析：</strong><MathText :content="v.explanation" /></div>
              </div>
            </div>
          </div>
          <div v-else class="correct-placeholder">该题暂无关联变式题。</div>
        </div>

        <div v-else class="tab-panel socratic-panel">
          <div class="socratic-steps">
            <button type="button" class="step-btn" :class="{ active: socraticStep === 1 }" :disabled="socraticLoading" @click="handleSocraticRequest(1)">
              <span class="step-idx">01</span>审题定位
            </button>
            <button type="button" class="step-btn" :class="{ active: socraticStep === 2 }" :disabled="socraticLoading" @click="handleSocraticRequest(2)">
              <span class="step-idx">02</span>思路脚手架
            </button>
            <button type="button" class="step-btn" :class="{ active: socraticStep === 3 }" :disabled="socraticLoading" @click="handleSocraticRequest(3)">
              <span class="step-idx">03</span>核对溯源
            </button>
          </div>
          <div v-if="selectedQuestion && (socraticHistory[selectedQuestion.id] || []).length" class="socratic-feed">
            <div v-for="(item, idx) in socraticHistory[selectedQuestion.id]" :key="idx" class="socratic-card">
              <div class="socratic-guide"><MathText :content="item.guide" block /></div>
            </div>
          </div>
        </div>
      </div>

      <div v-else class="m-q-card zero-q-empty">
        <AlertTriangle :size="22" color="#f59e0b" />
        <h3>未识别出有效题目</h3>
        <p>请检查图片清晰度或上方原卷影像，可点击重试解析或改用纯手写笔记入库。</p>
        <div class="zero-q-empty__ops">
          <el-button size="small" type="primary" :loading="retryingTask" @click="handleRetryFailedTask">重试解析</el-button>
          <el-button size="small" @click="router.push('/knowledge?import=1')">手写笔记入库</el-button>
          <el-button size="small" plain @click="router.push('/upload')">重新拍卷</el-button>
        </div>
      </div>
    </div>

    <el-dialog v-model="mobileImageLightboxOpen" append-to-body title="原卷高清对照" fullscreen>
      <div v-if="activePage" style="text-align: center">
        <img
          :src="activePage.processedImageUrl || activePage.rawImageUrl"
          alt="原卷高清"
          style="max-width: 100%; height: auto; border-radius: 8px"
        />
      </div>
    </el-dialog>

    <el-drawer
      v-if="!isMobile"
      v-model="scratchpadOpen"
      append-to-body
      direction="rtl"
      :size="isTablet ? '42vw' : '440px'"
      :modal="false"
      title="手写草稿演算板（支持触控笔）"
    >
      <TabletScratchpad :title="selectedQuestion ? `第${selectedQuestion.qid}题草稿` : '试卷草稿'" />
    </el-drawer>

    <CitationDrawer v-model="citationOpen" :chunk-code="activeChunkCode" :support-sim="activeSupportSim" />
    <QuestionReviewDrawer
      v-model="reviewOpen"
      :question="selectedQuestion"
      :page-image-url="activePage?.processedImageUrl || activePage?.rawImageUrl || null"
      :reanalyzing="reanalyzing"
      @saved="onQuestionSaved"
      @saved-and-reanalyze="onQuestionSavedAndReanalyze"
    />
    <TransferGlowOverlay
      :visible="reanalyzeGlow"
      step-one-text="正在按校对文本重算先修根因…"
      step-two-text="双校验归因队列已投递"
      detail="跳过重复 OCR，直接刷新引用闭合与掌握度快照"
      @done="reanalyzeGlow = false"
    />
  </div>
  </OpticalClickSpark>
</template>

<style scoped>
/* ── 精密审阅暗房氛围层：顶边光学微晕 + 胶片微粒 ── */
.task-page {
  position: relative;
  isolation: isolate;
}

.task-page > :not(.td-atmo) {
  position: relative;
  z-index: 1;
}

.td-atmo {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  overflow: hidden;
}

.td-atmo::before {
  content: '';
  position: absolute;
  inset: 0;
  background:
    radial-gradient(62% 38% at 24% 0%, rgba(56, 189, 248, 0.1) 0%, transparent 72%),
    radial-gradient(46% 32% at 86% 0%, rgba(45, 212, 191, 0.06) 0%, transparent 70%);
  -webkit-mask-image: linear-gradient(to bottom, #000 0%, transparent 100%);
  mask-image: linear-gradient(to bottom, #000 0%, transparent 100%);
}

.td-atmo::after {
  content: '';
  position: absolute;
  inset: 0;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
  mix-blend-mode: overlay;
  opacity: 0.036;
}

.task-header {
  align-items: center;
}

.td-masthead {
  background: transparent;
  border: none;
  border-radius: 0;
  box-shadow: none;
  padding: 2px 0 10px;
  margin-bottom: 0;
  gap: 12px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.td-title {
  font-size: 20px;
  line-height: 1.25;
  margin: 2px 0;
}

.td-summary-clamp {
  margin: 0;
  font-size: 12.5px;
  display: -webkit-box;
  -webkit-line-clamp: 1;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sub-tabs-glass {
  margin: 12px 0 10px;
}

/* A2: Elastic Panel Resize splitter */
.workbench-split :deep(.splitpanes__splitter) {
  position: relative;
  width: 12px !important;
  margin: 0 2px;
  background: transparent !important;
  border: none !important;
  cursor: col-resize;
  transition: width 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}

.workbench-split :deep(.splitpanes__splitter)::before {
  content: '';
  position: absolute;
  top: 50%;
  left: 50%;
  width: 3px;
  height: 44px;
  border-radius: 99px;
  transform: translate(-50%, -50%);
  background: rgba(98, 134, 170, 0.45);
  transition:
    height 0.26s cubic-bezier(0.34, 1.56, 0.64, 1),
    width 0.22s ease,
    background-color 0.22s ease,
    box-shadow 0.22s ease;
}

.workbench-split :deep(.splitpanes__splitter:hover)::before,
.workbench-split :deep(.splitpanes__splitter:active)::before {
  width: 5px;
  height: 82px;
  background: linear-gradient(180deg, #4ba3e3, #3da599);
  box-shadow: 0 0 14px rgba(75, 163, 227, 0.55);
}

.task-header__main {
  flex: 1;
  min-width: 280px;
}

.header-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  flex-shrink: 0;
  padding-top: 4px;
}

.metrics-bar {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  align-items: center;
  padding: 0;
  margin-bottom: 10px;
}

.td-telemetry-strip {
  min-height: 36px;
  background: rgba(8, 14, 24, 0.48);
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.metric-cell {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 14px;
  border-right: 1px solid rgba(148, 163, 184, 0.12);
  min-width: 0;
}

.metric-cell:last-child {
  border-right: none;
}

.metric-label {
  font-size: 11.5px;
  color: var(--ink-subtle);
  white-space: nowrap;
}

.metric-val {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink-primary);
  white-space: nowrap;
}

.metric-val--red {
  color: var(--vermilion);
}

.metric-val--jade {
  color: var(--jade);
}

.workbench-split {
  flex: 1 1 auto;
  min-height: 420px;
}

.split-col {
  overflow: hidden;
  height: 100%;
}

.right-col {
  display: flex;
  flex-direction: column;
  gap: 14px;
  /* 整页滚动模式下右栏不再自己滚：靠 flex 拉伸与左栏卷面等高，滚动交给主画布 */
  overflow: visible;
  align-self: stretch;
  height: auto;
  padding-right: 4px;
}

/* 归因详情卡吃掉右栏剩余高度，避免右栏比左栏短一截 */
.right-col > .detail-card {
  flex: 1 1 auto;
  min-height: 0;
}

.q-strip-card {
  padding: 12px 16px;
}

.td-darkroom-strip {
  background: rgba(11, 19, 31, 0.72);
  border-top: 1px solid rgba(148, 163, 184, 0.14);
  border-bottom: 1px solid rgba(148, 163, 184, 0.1);
}

.q-strip-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 10px;
  margin-bottom: 10px;
}

.filter-pills {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 6px;
}

.filter-pills button {
  border: 1px solid transparent;
  background: rgba(148, 163, 184, 0.08);
  color: var(--ink-secondary);
  padding: 4px 10px;
  border-radius: 4px;
  font-size: 12px;
  cursor: pointer;
}

.filter-pills button.active {
  background: rgba(56, 189, 248, 0.18);
  color: #e0f2fe;
  border-color: rgba(56, 189, 248, 0.45);
}

.strip-hint {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.q-num-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.q-chip {
  position: relative;
  min-width: 46px;
  height: 32px;
  padding: 0 11px;
  border-radius: 4px;
  border: 1px solid rgba(148, 163, 184, 0.18);
  background: rgba(15, 23, 38, 0.78);
  font-weight: 700;
  font-size: 12px;
  cursor: pointer;
  color: var(--ink-primary);
  transition: all 0.15s ease;
}

.q-chip--wrong {
  border-color: var(--vermilion-border);
  background: var(--vermilion-soft);
  color: var(--vermilion);
}

.q-chip--half {
  border-color: var(--amber-border);
  background: var(--amber-soft);
  color: var(--amber);
}

.q-chip--correct {
  border-color: var(--jade-border);
  background: var(--jade-soft);
  color: var(--jade);
}

.q-chip.active {
  background: var(--brand-indigo);
  border-color: var(--brand-indigo);
  color: #FFFFFF;
  box-shadow: 0 3px 10px rgba(29, 59, 99, 0.22);
}

.review-dot {
  position: absolute;
  top: -3px;
  right: -3px;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--amber);
  border: 2px solid #FFFFFF;
}

.detail-card {
  padding: 18px 20px 22px;
}

.td-darkroom-pane {
  background: rgba(11, 19, 31, 0.72);
  border-top: 1px solid rgba(148, 163, 184, 0.16);
}

.detail-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 14px;
}

.detail-badges {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.detail-ops {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  flex-shrink: 0;
}

.q-index-tag {
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 700;
  color: var(--ink-primary);
}

.stem-box {
  padding: 14px 16px;
  background: rgba(7, 13, 23, 0.56);
  border: none;
  border-left: 2px solid rgba(148, 163, 184, 0.34);
  border-radius: 0;
  font-size: 14.5px;
}

.options-grid {
  margin-top: 10px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px 14px;
}

.opt-item {
  font-size: 13.5px;
  color: var(--ink-secondary);
}

.student-answer {
  margin-top: 12px;
  padding: 10px 14px;
  background: var(--bg-surface-muted);
  border-left: 3px solid var(--brand-indigo);
  border-radius: 0 8px 8px 0;
  font-size: 13.5px;
}

.ans-label {
  font-weight: 600;
  color: var(--brand-indigo);
}

.ans-empty {
  color: var(--ink-muted);
  font-style: italic;
}

.review-alert-bar {
  margin-top: 10px;
  padding: 9px 12px;
  border-radius: 8px;
  background: rgba(245, 183, 49, 0.12);
  border: 1px solid rgba(245, 183, 49, 0.35);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.review-alert-text {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--amber, #b54708);
}

.kp-row {
  margin-top: 12px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.kp-tag--link {
  cursor: pointer;
  font-family: inherit;
  transition: border-color 0.16s ease, color 0.16s ease, background-color 0.16s ease;
}

.kp-tag--link:hover {
  border-color: rgba(56, 189, 248, 0.55);
  color: #e0f2fe;
  background: rgba(56, 189, 248, 0.14);
}

.kp-tag {
  font-size: 12px;
  color: var(--ink-secondary);
  background: var(--bg-surface-inset);
  padding: 3px 9px;
  border-radius: 6px;
}

.kp-tag code {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--brand-indigo);
  margin-left: 4px;
}

.sub-tabs {
  margin-top: 18px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  border-bottom: 1px solid var(--border-hairline);
  padding-bottom: 10px;
}

.sub-tabs button {
  display: inline-flex;
  align-items: center;
  white-space: nowrap;
  gap: 5px;
  border: none;
  background: transparent;
  padding: 7px 12px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-muted);
  cursor: pointer;
}

.sub-tabs button.active {
  background: var(--brand-indigo-soft);
  color: var(--brand-indigo);
}

.tab-panel {
  margin-top: 14px;
}

.diag-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.sim-chip {
  font-size: 12px;
  color: var(--jade);
  font-weight: 600;
}

.advice-box {
  padding: 12px 15px;
  border-radius: 0;
  background: linear-gradient(90deg, rgba(245, 183, 49, 0.11) 0%, rgba(245, 183, 49, 0.025) 100%);
  border: none;
  border-left: 2px solid rgba(245, 183, 49, 0.72);
  clip-path: polygon(0 0, calc(100% - 12px) 0, 100% 12px, 100% 100%, 0 100%);
  font-size: 13.5px;
  margin-bottom: 14px;
}

.claims-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.claim-item {
  display: flex;
  gap: 12px;
  padding: 12px 15px;
  border-radius: 0;
  border: none;
  border-left: 2px solid rgba(56, 189, 248, 0.5);
  background: rgba(15, 25, 40, 0.68);
  clip-path: polygon(0 0, calc(100% - 12px) 0, 100% 12px, 100% 100%, 0 100%);
}

.claim-no {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--brand-indigo);
  background: var(--brand-indigo-soft);
  width: 26px;
  height: 26px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.claim-content {
  flex: 1;
  font-size: 13.5px;
}

.claim-refs {
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.cite-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid #C5D5E8;
  background: var(--brand-indigo-soft);
  color: var(--brand-indigo);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s ease;
}

.cite-btn:hover {
  background: var(--brand-indigo);
  color: #FFFFFF;
}

.variants-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.variant-card {
  padding: 14px 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
}

.variant-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.diff-tag {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.variant-toggle {
  margin-top: 10px;
}

.reveal-btn {
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--brand-indigo);
  font-size: 12px;
  font-weight: 600;
  padding: 4px 12px;
  border-radius: 6px;
  cursor: pointer;
}

.variant-solution {
  margin-top: 10px;
  padding: 10px 12px;
  background: var(--jade-soft);
  border: 1px solid var(--jade-border);
  border-radius: 8px;
  font-size: 13px;
}

.micro-quiz-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 10px;
  padding-top: 9px;
  border-top: 1px dashed var(--jade-border);
}

.micro-quiz-label {
  font-size: 12px;
  color: var(--ink-muted);
  font-weight: 600;
}

.quiz-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
}

.quiz-btn--ok {
  color: var(--jade);
  border-color: var(--jade-border);
}

.quiz-btn--ok:hover {
  background: #d1fae5;
}

.quiz-btn--warn {
  color: var(--amber);
  border-color: var(--amber-border);
}

.quiz-btn--warn:hover {
  background: var(--amber-soft);
}

.quiz-feedback {
  margin-top: 8px;
  font-size: 12px;
  color: var(--ink-primary);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 6px;
  padding: 6px 10px;
}

.socratic-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.socratic-intro {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
}

.socratic-title {
  font-size: 13.5px;
  font-weight: 650;
  color: var(--ink-primary);
}

.socratic-sub {
  margin: 3px 0 0;
  font-size: 12px;
  color: var(--ink-muted);
}

.socratic-steps {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.step-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-secondary);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.step-btn.active {
  border-color: var(--accent-indigo);
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
}

.step-idx {
  font-size: 11px;
  font-family: var(--font-mono);
  opacity: 0.75;
}

.socratic-input-row {
  display: flex;
  gap: 8px;
}

.socratic-input {
  flex: 1;
  min-width: 0;
  height: 32px;
  padding: 0 10px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-primary);
  font-size: 12.5px;
  outline: none;
}

.socratic-input:focus {
  border-color: var(--accent-indigo);
}

.socratic-feed {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.socratic-card {
  padding: 12px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
}

.socratic-card--user {
  background: var(--brand-indigo-soft);
  border-color: var(--accent-indigo-border);
  margin-left: 24px;
}

.variant-answer-box {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.variant-textarea {
  width: 100%;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  padding: 8px 10px;
  font-family: var(--font-sans);
  font-size: 12.8px;
  color: var(--ink-primary);
  background: var(--bg-surface);
  resize: vertical;
  outline: none;
}

.variant-textarea:focus {
  border-color: var(--accent-indigo);
}

.socratic-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.socratic-step-tag {
  font-size: 12px;
  font-weight: 700;
  color: var(--ink-primary);
}

.socratic-badge {
  font-size: 11px;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 999px;
}

.socratic-badge.safe {
  background: var(--jade-soft);
  color: var(--jade);
  border: 1px solid var(--jade-border);
}

.socratic-badge.full {
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
  border: 1px solid var(--accent-indigo-border);
}

.socratic-guide {
  font-size: 13px;
  color: var(--ink-primary);
  line-height: 1.65;
}

.socratic-q {
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  background: var(--bg-surface);
  border-left: 3px solid var(--accent-indigo);
  font-size: 12.5px;
  color: var(--ink-secondary);
}

.correct-placeholder {
  padding: 28px 18px;
  text-align: center;
  color: var(--ink-muted);
  background: var(--bg-surface-muted);
  border-radius: var(--radius-md);
  font-size: 13.5px;
}

.tab-slide-enter-active,
.tab-slide-leave-active {
  transition: opacity 0.16s ease, transform 0.2s cubic-bezier(0.22, 1, 0.36, 1);
}

.tab-slide-enter-from {
  opacity: 0;
  transform: translateY(6px);
}

.tab-slide-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

@media (max-width: 1180px) {
  .metrics-bar {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    row-gap: 8px;
  }
  .metric-cell {
    border-right: none;
  }
  .workbench-split {
    flex-direction: column !important;
    gap: 16px;
    min-height: auto;
  }
  .workbench-split :deep(> .splitpanes__pane) {
    width: 100% !important;
    height: auto !important;
  }
  .workbench-split :deep(> .splitpanes__pane:first-child) {
    height: min(40vh, 420px) !important;
    max-height: 420px;
  }
  .workbench-split :deep(> .splitpanes__splitter) {
    display: none !important;
  }
}

@media (max-width: 1024px) {
  .task-header {
    padding: 12px 16px;
    margin-bottom: 10px;
  }
  .metrics-bar {
    margin-bottom: 10px;
    padding: 6px 4px;
  }
}

.m-task-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 12px;
  margin-bottom: 8px;
  border-radius: 12px;
  border: 1px solid rgba(56, 189, 248, 0.2);
  background: rgba(15, 25, 38, 0.9);
}

.m-task-head__info {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
}

.m-task-head__tag {
  flex-shrink: 0;
  padding: 2px 7px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.14);
  border: 1px solid rgba(56, 189, 248, 0.28);
  color: #7dd3fc;
  font-size: 11px;
  font-weight: 600;
}

.m-task-head__title {
  margin: 0;
  min-width: 0;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.m-task {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.m-paper-bar {
  border-radius: 12px;
  border: 1px solid rgba(56, 189, 248, 0.2);
  background: rgba(15, 25, 38, 0.9);
  overflow: hidden;
}

.m-paper-toggle {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border: none;
  background: transparent;
  color: var(--ink-primary);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.m-paper-toggle__ops {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.m-score-inline {
  font-size: 12px;
  color: #38bdf8;
}

.m-paper-thumb-wrap {
  padding: 0 12px 12px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  cursor: pointer;
}

.m-paper-thumb {
  width: 100%;
  max-height: 220px;
  object-fit: contain;
  border-radius: 8px;
  background: #0d1520;
}

.m-paper-placeholder {
  width: 100%;
  padding: 24px 12px;
  border-radius: 8px;
  background: #0d1520;
  color: var(--ink-muted);
  font-size: 12px;
  text-align: center;
}

.m-paper-zoom-tip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: #7dd3fc;
}

.m-filter-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}

.m-filter-pill {
  min-height: 34px;
  border-radius: 9px;
  border: 1px solid var(--border-hairline);
  background: rgba(15, 25, 38, 0.8);
  color: var(--ink-muted);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.m-filter-pill.active {
  border-color: #38bdf8;
  background: rgba(56, 189, 248, 0.16);
  color: #e0f2fe;
}

.m-q-strip {
  display: flex;
  gap: 6px;
  overflow-x: auto;
  padding-bottom: 4px;
  scrollbar-width: none;
}

.m-q-strip::-webkit-scrollbar {
  display: none;
}

.m-q-card {
  padding: 12px;
  border-radius: 14px;
  background: rgba(15, 25, 39, 0.9);
  border: 1px solid rgba(56, 86, 118, 0.42);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.m-q-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.m-swipe-hint {
  font-size: 11px;
  color: var(--ink-subtle);
}

.m-q-ops {
  display: grid;
  grid-template-columns: 1.2fr 1fr 0.8fr;
  gap: 6px;
}

.m-op-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  min-height: 40px;
  border-radius: 10px;
  border: 1px solid var(--border-hairline);
  background: rgba(15, 25, 38, 0.88);
  color: var(--ink-primary);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.m-op-btn--primary {
  background: linear-gradient(135deg, #2f94ea 0%, #1d64b8 100%);
  border-color: rgba(56, 189, 248, 0.4);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18);
  color: #ffffff;
}

.m-q-card .sub-tabs-glass :deep(.glass-tabs) {
  width: 100%;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.m-q-card .sub-tabs-glass :deep(.glass-tabs__btn) {
  padding: 6px 4px;
  justify-content: center;
  font-size: 11.5px;
  gap: 3px;
}

.task-state-card {
  padding: 22px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.task-state-card--error {
  border-color: rgba(244, 63, 94, 0.42);
}

.task-state-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.task-state-card__title {
  margin: 4px 0 0;
  font-size: 17px;
  color: var(--ink-primary);
}

.task-state-card__pct {
  font-size: 20px;
  color: #38bdf8;
}

.task-state-card__desc {
  margin: 0;
  font-size: 13px;
  color: var(--ink-muted);
}

.task-state-card__err {
  margin: 0;
  padding: 10px 12px;
  border-radius: 8px;
  background: rgba(244, 63, 94, 0.1);
  border: 1px solid rgba(244, 63, 94, 0.35);
  color: #fda4af;
  font-size: 13px;
}

.task-state-card__ops {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.zero-q-empty {
  padding: 28px 18px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 10px;
}

.zero-q-empty h3 {
  margin: 0;
  font-size: 15.5px;
  color: var(--ink-primary);
}

.zero-q-empty p {
  margin: 0;
  max-width: 460px;
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--ink-muted);
}

.zero-q-empty__ops {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  margin-top: 4px;
}

.m-export-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}

.m-export-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  min-height: 36px;
  border-radius: 9px;
  border: 1px solid var(--border-hairline);
  background: rgba(15, 25, 38, 0.88);
  color: var(--ink-secondary);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.m-export-btn--accent {
  border-color: rgba(56, 189, 248, 0.4);
  background: rgba(56, 189, 248, 0.14);
  color: #e0f2fe;
}
</style>
