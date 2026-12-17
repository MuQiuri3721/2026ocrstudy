<script setup lang="ts">
import { computed, nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import { Splitpanes, Pane } from 'splitpanes'
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Clock3,
  Download,
  Edit3,
  FolderTree,
  GitBranch,
  Lightbulb,
  Printer,
  RefreshCw,
  Send,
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
import { useSubjectStore } from '@/stores/subject'
import ImageBboxViewer from '@/components/ImageBboxViewer.vue'
import MathText from '@/components/MathText.vue'
import PrerequisiteGraph from '@/components/PrerequisiteGraph.vue'
import CitationDrawer from '@/components/CitationDrawer.vue'
import QuestionReviewDrawer from '@/components/QuestionReviewDrawer.vue'
import GlassTabs from '@/components/motion/GlassTabs.vue'
import NotesHighlighter from '@/components/motion/NotesHighlighter.vue'
import OpticalClickSpark from '@/components/motion/OpticalClickSpark.vue'
import TransferGlowOverlay from '@/components/motion/TransferGlowOverlay.vue'

const route = useRoute()
const router = useRouter()
const subjectStore = useSubjectStore()

const loading = ref(true)
const reanalyzing = ref(false)
const task = ref<ParseTaskItem | null>(null)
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
  await Promise.all(jobs)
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
  const tag = (e.target as HTMLElement | null)?.tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA' || reviewOpen.value) return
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

async function loadAll() {
  if (route.name !== 'task-detail') return
  loading.value = true
  emptyNoTasks.value = false
  clearLoadError()
  try {
    let resolvedId = taskId.value
    if (!resolvedId) {
      resolvedId = await resolveFallbackTaskId()
      if (!resolvedId) {
        emptyNoTasks.value = true
        task.value = null
        return
      }
      if (route.name !== 'task-detail') return
      await router.replace(`/task/${resolvedId}`)
      return
    }

    let t: ParseTaskItem
    try {
      t = await api.getTask(resolvedId)
    } catch (firstErr) {
      // 切换离线/实时模式或访问已删任务时自动跳转到当前用户最新可用任务
      const fallbackId = await resolveFallbackTaskId()
      if (fallbackId && fallbackId !== resolvedId) {
        await router.replace(`/task/${fallbackId}`)
        return
      }
      throw firstErr
    }

    const [qs, an, vs] = await Promise.all([
      api.getTaskQuestions(resolvedId),
      api.getTaskAnalysis(resolvedId),
      api.getTaskVariants(resolvedId)
    ])
    if (hydrateOwnerTaskId !== resolvedId) {
      clearBlobUrls()
      hydrateOwnerTaskId = resolvedId
    }
    task.value = t
    questions.value = qs
    analysis.value = an
    variants.value = vs
    void hydrateServerPageImages(t)
    // 默认聚焦首道错题，直奔核心归因体验；带 ?q= 参数时优先落到指定题
    const wantedQ = String(route.query.q || '')
    const byQuery = wantedQ
      ? qs.find((q) => String(q.id) === wantedQ || q.qid === wantedQ)
      : undefined
    const firstWrong = qs.find((q) => q.markType === 'wrong')
    selectedQuestionId.value = byQuery?.id ?? firstWrong?.id ?? qs[0]?.id ?? null
    if (byQuery) {
      await nextTick()
      document.querySelector('.viewer-shell')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  } catch (err) {
    captureLoadError(err, '加载试卷解析结果失败')
    toast.error(err instanceof Error ? err.message : '加载试卷解析结果失败')
  } finally {
    loading.value = false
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
    toast.success('已按校对后文本直投 queue:agent 重新归因（跳过 OCR，零额外识别费）')
    const deadline = Date.now() + 30000
    while (Date.now() < deadline) {
      await new Promise((resolve) => window.setTimeout(resolve, 1400))
      const latest = await api.getTask(id)
      if (latest.status === 'SUCCEEDED' || latest.status === 'PARTIAL' || latest.status === 'FAILED') {
        break
      }
    }
    await loadAll()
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
  if (!task.value) return
  try {
    const md = await api.exportTaskMarkdown(task.value.id)
    triggerMarkdownDownload(`${task.value.taskNo}-错题归因笔记.md`, md)
    toast.success('Markdown 错题与知识卡片包已导出（兼容 Obsidian / Notion）')
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '导出失败')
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
  if (!selectedQuestion.value) return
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
    socraticThought.value = ''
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
  window.removeEventListener('keydown', handleKeyNav)
})
onBeforeUnmount(() => {
  hydrateOwnerTaskId = null
  clearBlobUrls()
  window.removeEventListener('keydown', handleKeyNav)
})
</script>

<template>
  <OpticalClickSpark>
  <div class="page-container is-fill" v-loading="loading">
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

    <header v-if="task" class="page-header optical-frame task-header">
      <div class="task-header__main">
        <div class="telemetry-tag num-tabular">
          SPECIMEN AUDIT // {{ task.subjectName || subjectStore.getSubjectName(task.subject) }} · {{ task.taskNo }} · {{ task.traceId }} · {{ analysis?.model || 'DeepSeek Guard' }}
        </div>
        <h1 class="page-header__title">{{ task.fileName }}</h1>
        <p class="page-header__subtitle">{{ analysis?.summary }}</p>
      </div>
      <div class="header-actions">
        <el-button size="small" :loading="reanalyzing" @click="handleReanalyze">
          <RefreshCw :size="13" style="margin-right: 5px" />免 OCR 重新归因
        </el-button>
        <el-button size="small" @click="handleExportMarkdown">
          <Download :size="13" style="margin-right: 5px" />导出 MD
        </el-button>
        <el-button size="small" :loading="exportingVault" @click="handleExportObsidianVault">
          <FolderTree :size="13" style="margin-right: 5px" />Obsidian Vault
        </el-button>
        <el-button size="small" type="primary" @click="router.push(`/report/${task.id}`)">
          <Printer :size="13" style="margin-right: 5px" />打印级 PDF 报告
        </el-button>
      </div>
    </header>

    <!-- 紧凑单行工程指标条（首屏即见核心工作台） -->
    <section v-if="analysis" class="metrics-bar paper-card optical-frame num-tabular">
      <div class="metric-cell">
        <span class="metric-label">卷面得分</span>
        <strong class="metric-val">{{ scoreSummary.hasGraded ? `${scoreSummary.earned} / ${scoreSummary.full}` : '未批改' }}</strong>
      </div>
      <div class="metric-cell">
        <span class="metric-label">错题 / 半对</span>
        <strong class="metric-val metric-val--red">{{ scoreSummary.wrongCnt }} / {{ questions.length }} 题</strong>
      </div>
      <div class="metric-cell">
        <span class="metric-label">低置信 VLM 复核</span>
        <strong class="metric-val">{{ (analysis.vlmTriggerRate * 100).toFixed(1) }}%</strong>
      </div>
      <div class="metric-cell">
        <span class="metric-label">引用 ID 违规率</span>
        <strong class="metric-val metric-val--jade">{{ (analysis.citationViolationRate * 100).toFixed(1) }}% 闭合</strong>
      </div>
      <div class="metric-cell">
        <span class="metric-label">二次校验拒答率</span>
        <strong class="metric-val">{{ (analysis.refusalRate * 100).toFixed(1) }}%</strong>
      </div>
    </section>

    <!-- 核心可拖拽双栏工作台（Splitpanes） -->
    <Splitpanes v-if="task" class="workbench-split fill-grow">
      <Pane :size="47" :min-size="32" class="split-col">
        <ImageBboxViewer
          v-if="activePage"
          :page="activePage"
          :questions="questions"
          :selected-question-id="selectedQuestionId"
          @select-question="(id) => (selectedQuestionId = id)"
        />
      </Pane>

      <Pane :size="53" :min-size="38" class="split-col right-col">
        <div class="paper-card optical-frame q-strip-card">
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
        <div v-if="selectedQuestion" class="paper-card optical-frame detail-card">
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
            <MathText :content="selectedQuestion.answerText" />
          </div>

          <div class="kp-row">
            <span v-for="kp in selectedQuestion.knowledgePoints" :key="kp.kpCode" class="kp-tag">
              {{ kp.kpName }}<code v-if="kp.kpName !== kp.kpCode">{{ kp.kpCode }}</code>
            </span>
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
              <div class="diag-banner">
                <span class="red-stamp">{{ selectedAnalysis.errorType }}</span>
                <span class="sim-chip num-tabular">
                  语义支撑下界 {{ selectedAnalysis.minSupportSim.toFixed(3) }} · 引用 100% 闭合 · 划选文字可荧光标色
                </span>
              </div>
              <NotesHighlighter :key="selectedQuestion.id">
                <div class="advice-box">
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
            />
            <div v-else class="correct-placeholder">本题无上游薄弱根因告警。</div>
          </div>

          <!-- Tab 3: 同考点变式题 + 交互式微测验掌握度回流 -->
          <div v-else-if="activeTab === 'variants'" key="variants" class="tab-panel">
            <div v-if="selectedVariants.length" v-auto-animate class="variants-list">
              <div v-for="v in selectedVariants" :key="v.id" class="variant-card">
                <div class="variant-head">
                  <span class="pill-badge pill-badge--indigo">{{ v.kpName }}</span>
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
                @keydown.enter.prevent="handleSocraticRequest(socraticStep)"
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
      </Pane>
    </Splitpanes>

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
.task-header {
  align-items: flex-start;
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
  padding: 8px 4px;
  margin-bottom: 16px;
}

.metric-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 4px 12px;
  border-right: 1px solid var(--border-hairline);
  min-width: 0;
}

.metric-cell:last-child {
  border-right: none;
}

.metric-label {
  font-size: 12px;
  color: var(--ink-muted);
  white-space: nowrap;
}

.metric-val {
  font-size: 14.5px;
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
  padding: 14px 16px;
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
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  cursor: pointer;
}

.filter-pills button.active {
  background: var(--brand-indigo);
  color: #FFFFFF;
  border-color: var(--brand-indigo);
}

.strip-hint {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.q-num-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.q-chip {
  position: relative;
  min-width: 48px;
  height: 34px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  font-weight: 700;
  font-size: 12.5px;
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
  padding: 20px 22px 24px;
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
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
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
  padding: 12px 14px;
  border-radius: var(--radius-md);
  background: rgba(245, 183, 49, 0.1);
  border: 1px solid rgba(245, 183, 49, 0.32);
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
  padding: 12px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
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
  .workbench-split :deep(> .splitpanes__splitter) {
    display: none !important;
  }
}
</style>
