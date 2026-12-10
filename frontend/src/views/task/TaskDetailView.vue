<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  AlertTriangle,
  BookOpen,
  Clock3,
  Download,
  Edit3,
  GitBranch,
  Printer,
  RefreshCw,
  ShieldCheck,
  Sparkles
} from 'lucide-vue-next'
import { api } from '@/api/client'
import type { ParseTaskItem, QuestionItem, TaskAnalysisBundle, VariantQuestionItem } from '@/types/domain'
import { triggerMarkdownDownload } from '@/utils/markdownExport'
import { useSubjectStore } from '@/stores/subject'
import ImageBboxViewer from '@/components/ImageBboxViewer.vue'
import MathText from '@/components/MathText.vue'
import PrerequisiteGraph from '@/components/PrerequisiteGraph.vue'
import CitationDrawer from '@/components/CitationDrawer.vue'
import QuestionReviewDrawer from '@/components/QuestionReviewDrawer.vue'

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
const activeTab = ref<'diagnosis' | 'graph' | 'variants'>('diagnosis')
const revealedVariants = ref<Record<number, boolean>>({})

const citationOpen = ref(false)
const activeChunkCode = ref<string | null>(null)
const activeSupportSim = ref<number | null>(null)
const reviewOpen = ref(false)
const enqueuedIds = ref<Record<number, boolean>>({})
const activeBlobUrls: string[] = []

function clearBlobUrls() {
  while (activeBlobUrls.length) {
    const u = activeBlobUrls.pop()
    if (u) URL.revokeObjectURL(u)
  }
}

async function hydrateServerPageImages(t: ParseTaskItem) {
  if (!t.pages?.length) return
  for (const p of t.pages) {
    if (p.serverRawPath) {
      const url = await api.fetchPageImageBlobUrl(t.id, p.pageNo, 'raw')
      if (url) {
        activeBlobUrls.push(url)
        p.rawImageUrl = url
      }
    }
    if (p.serverProcessedPath) {
      const url = await api.fetchPageImageBlobUrl(t.id, p.pageNo, 'processed')
      if (url) {
        activeBlobUrls.push(url)
        p.processedImageUrl = url
      }
    }
  }
}

async function handleEnqueueReview() {
  if (!selectedQuestion.value || !task.value) return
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
  ElMessage.success(
    res.added
      ? `已将第 ${selectedQuestion.value.qid} 题加入 FSRS 今日复习队列（当前待复习 ${res.totalDue} 题）`
      : `第 ${selectedQuestion.value.qid} 题已在今日 FSRS 复习队列中`
  )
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

const selectedVariants = computed(() => {
  if (!selectedQuestion.value) return []
  return variants.value.filter((v) => v.questionId === selectedQuestion.value?.id)
})

const scoreSummary = computed(() => {
  const earned = questions.value.reduce((s, q) => s + (q.score ?? 0), 0)
  const full = questions.value.reduce((s, q) => s + q.fullScore, 0)
  const wrongCnt = questions.value.filter((q) => q.markType === 'wrong' || q.markType === 'half').length
  return { earned, full, wrongCnt }
})

async function resolveFallbackTaskId(): Promise<number | null> {
  try {
    const scoped = await api.listTasks(undefined, subjectStore.activeSubject)
    const preferredScoped = scoped.find((t) => t.status === 'SUCCEEDED') || scoped[0]
    if (preferredScoped) return preferredScoped.id
    const list = await api.listTasks()
    const preferred = list.find((t) => t.status === 'SUCCEEDED') || list[0]
    return preferred ? preferred.id : null
  } catch {
    return null
  }
}

async function loadAll() {
  loading.value = true
  emptyNoTasks.value = false
  try {
    let resolvedId = taskId.value
    if (!resolvedId) {
      resolvedId = await resolveFallbackTaskId()
      if (!resolvedId) {
        emptyNoTasks.value = true
        task.value = null
        return
      }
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
    clearBlobUrls()
    task.value = t
    questions.value = qs
    analysis.value = an
    variants.value = vs
    void hydrateServerPageImages(t)
    // 默认聚焦首道错题，直奔核心归因体验
    const firstWrong = qs.find((q) => q.markType === 'wrong')
    selectedQuestionId.value = firstWrong?.id ?? qs[0]?.id ?? null
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '加载试卷解析结果失败')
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
    await api.reanalyzeTask(task.value.id)
    ElMessage.success('已按校对后文本直投 queue:agent 重新归因（跳过 OCR，零额外识别费）')
    window.setTimeout(() => {
      loadAll()
    }, 1500)
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '重跑失败')
  } finally {
    reanalyzing.value = false
  }
}

async function handleExportMarkdown() {
  if (!task.value) return
  try {
    const md = await api.exportTaskMarkdown(task.value.id)
    triggerMarkdownDownload(`${task.value.taskNo}-错题归因笔记.md`, md)
    ElMessage.success('Markdown 错题与知识卡片包已导出（兼容 Obsidian / Notion）')
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '导出失败')
  }
}

function markBadge(mark: QuestionItem['markType']): { label: string; cls: string } {
  if (mark === 'correct') return { label: '正确', cls: 'pill-badge--jade' }
  if (mark === 'wrong') return { label: '红笔判错', cls: 'pill-badge--vermilion' }
  if (mark === 'half') return { label: '部分得分', cls: 'pill-badge--amber' }
  return { label: '未批改', cls: 'pill-badge--muted' }
}

watch(rawTaskParam, loadAll)
onMounted(() => {
  loadAll()
  window.addEventListener('keydown', handleKeyNav)
})
onBeforeUnmount(() => {
  clearBlobUrls()
  window.removeEventListener('keydown', handleKeyNav)
})
</script>

<template>
  <div class="page-container" v-loading="loading">
    <div v-if="!loading && emptyNoTasks" class="paper-card" style="padding: 48px 24px; text-align: center">
      <div style="font-family: var(--font-serif); font-size: 18px; font-weight: 600; color: var(--ink-primary)">
        当前账号暂无已完成解析的试卷
      </div>
      <p style="margin: 8px 0 18px; font-size: 13px; color: var(--ink-secondary)">
        请先上传一张高中数学试卷图片或 PDF，系统将自动完成透视矫正、页眉脱敏与双校验归因。
      </p>
      <el-button type="primary" @click="router.push('/upload')">前往上传试卷</el-button>
    </div>

    <header v-if="task" class="page-header">
      <div>
        <div class="page-header__eyebrow num-tabular">
          {{ task.subjectName || subjectStore.getSubjectName(task.subject) }} · {{ task.taskNo }} · TRACE {{ task.traceId }} · {{ analysis?.model || 'DeepSeek Guard' }}
        </div>
        <h1 class="page-header__title">{{ task.fileName }}</h1>
        <p class="page-header__subtitle">{{ analysis?.summary }}</p>
      </div>
      <div class="header-actions">
        <el-button :loading="reanalyzing" @click="handleReanalyze">
          <RefreshCw :size="14" style="margin-right: 5px" />免 OCR 重新归因
        </el-button>
        <el-button @click="handleExportMarkdown">
          <Download :size="14" style="margin-right: 5px" />导出 Markdown
        </el-button>
        <el-button type="primary" @click="router.push(`/report/${task.id}`)">
          <Printer :size="14" style="margin-right: 5px" />打印级 PDF 报告
        </el-button>
      </div>
    </header>

    <!-- 可验证工程指标条 -->
    <section v-if="analysis" class="metrics-strip num-tabular">
      <div class="metric-pill">
        <span class="metric-label">卷面得分</span>
        <strong class="metric-val">{{ scoreSummary.earned }} / {{ scoreSummary.full }}</strong>
      </div>
      <div class="metric-pill">
        <span class="metric-label">错题 / 半对</span>
        <strong class="metric-val metric-val--red">{{ scoreSummary.wrongCnt }} / {{ questions.length }} 题</strong>
      </div>
      <div class="metric-pill">
        <span class="metric-label">低置信 VLM 复核率</span>
        <strong class="metric-val">{{ (analysis.vlmTriggerRate * 100).toFixed(1) }}%</strong>
      </div>
      <div class="metric-pill">
        <span class="metric-label">引用 ID 违规率</span>
        <strong class="metric-val metric-val--jade">{{ (analysis.citationViolationRate * 100).toFixed(1) }}%（闭合）</strong>
      </div>
      <div class="metric-pill">
        <span class="metric-label">二次校验拒答率</span>
        <strong class="metric-val">{{ (analysis.refusalRate * 100).toFixed(1) }}%</strong>
      </div>
    </section>

    <!-- 核心双栏工作台 -->
    <div v-if="task" class="workbench-grid">
      <!-- 左栏：原图 vs 脱敏图 + 题目 bbox 交互 -->
      <div class="left-col">
        <ImageBboxViewer
          v-if="task.pages && task.pages.length"
          :page="task.pages[0]"
          :questions="questions"
          :selected-question-id="selectedQuestionId"
          @select-question="(id) => (selectedQuestionId = id)"
        />
      </div>

      <!-- 右栏：题号导航条 + 题目卡片 + 深度归因/先修图/变式题 -->
      <div class="right-col">
        <div class="paper-card q-strip-card">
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

          <div class="q-num-grid">
            <button
              v-for="q in filteredQuestions"
              :key="q.id"
              type="button"
              class="q-chip num-tabular"
              :class="[
                `q-chip--${q.markType}`,
                { active: q.id === selectedQuestion?.id, review: q.needsReview }
              ]"
              @click="selectedQuestionId = q.id"
            >
              <span>Q{{ q.qid }}</span>
              <span v-if="q.needsReview" class="review-dot" title="低置信待人工校对" />
            </button>
          </div>
        </div>

        <!-- 当前选中题目详情与深度归因 -->
        <div v-if="selectedQuestion" class="paper-card detail-card">
          <div class="detail-head">
            <div class="detail-badges">
              <span class="q-index-tag num-tabular">第 {{ selectedQuestion.qid }} 题</span>
              <span class="pill-badge" :class="markBadge(selectedQuestion.markType).cls">
                {{ markBadge(selectedQuestion.markType).label }} · {{ selectedQuestion.score ?? 0 }}/{{ selectedQuestion.fullScore }}分
              </span>
              <span v-if="selectedQuestion.needsReview" class="pill-badge pill-badge--amber">
                <AlertTriangle :size="12" />置信度 {{ (selectedQuestion.ocrConfidence * 100).toFixed(0) }}% · 建议校对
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

          <!-- 诊断三标签：归因溯源 / 先修图 / 变式巩固 -->
          <div class="sub-tabs">
            <button type="button" :class="{ active: activeTab === 'diagnosis' }" @click="activeTab = 'diagnosis'">
              <ShieldCheck :size="14" />双校验归因与溯源
            </button>
            <button type="button" :class="{ active: activeTab === 'graph' }" @click="activeTab = 'graph'">
              <GitBranch :size="14" />先修链根因图谱
            </button>
            <button type="button" :class="{ active: activeTab === 'variants' }" @click="activeTab = 'variants'">
              <Sparkles :size="14" />同考点变式题 ({{ selectedVariants.length }})
            </button>
          </div>

          <!-- Tab 1: 归因与引用角标 -->
          <div v-if="activeTab === 'diagnosis'" class="tab-panel">
            <template v-if="selectedAnalysis">
              <div class="diag-banner">
                <span class="pill-badge pill-badge--vermilion">{{ selectedAnalysis.errorType }}</span>
                <span class="sim-chip num-tabular">
                  语义支撑下界 {{ selectedAnalysis.minSupportSim.toFixed(3) }} · 引用 100% 闭合
                </span>
              </div>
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
            </template>
            <div v-else class="correct-placeholder">
              本题作答正确，无需错题归因。点击其他标红错题可查看双校验溯源与先修根因链。
            </div>
          </div>

          <!-- Tab 2: 先修链根因有向图 -->
          <div v-else-if="activeTab === 'graph'" class="tab-panel">
            <PrerequisiteGraph
              v-if="selectedAnalysis && selectedAnalysis.rootCauseChain.length"
              :nodes="selectedAnalysis.rootCauseChain"
              :edges="selectedAnalysis.rootCauseEdges"
            />
            <div v-else class="correct-placeholder">本题无上游薄弱根因告警。</div>
          </div>

          <!-- Tab 3: 同考点 3 道变式题 -->
          <div v-else class="tab-panel">
            <div v-if="selectedVariants.length" class="variants-list">
              <div v-for="v in selectedVariants" :key="v.id" class="variant-card">
                <div class="variant-head">
                  <span class="pill-badge pill-badge--indigo">{{ v.kpName }}</span>
                  <span class="num-tabular diff-tag">难度系数 {{ v.difficulty.toFixed(2) }}</span>
                </div>
                <MathText :content="v.stem" block />
                <div class="variant-toggle">
                  <button
                    type="button"
                    class="reveal-btn"
                    @click="revealedVariants[v.id] = !revealedVariants[v.id]"
                  >
                    {{ revealedVariants[v.id] ? '收起参考答案与解析' : '展开参考答案与解析' }}
                  </button>
                </div>
                <div v-if="revealedVariants[v.id]" class="variant-solution">
                  <div><strong>参考答案：</strong><MathText :content="v.answer" /></div>
                  <div style="margin-top: 6px"><strong>解析：</strong><MathText :content="v.explanation" /></div>
                </div>
              </div>
            </div>
            <div v-else class="correct-placeholder">该题暂无关联变式题（选中第 2、5、6 题可查看完整同考点变式巩固）。</div>
          </div>
        </div>
      </div>
    </div>

    <CitationDrawer v-model="citationOpen" :chunk-code="activeChunkCode" :support-sim="activeSupportSim" />
    <QuestionReviewDrawer v-model="reviewOpen" :question="selectedQuestion" @saved="onQuestionSaved" />
  </div>
</template>

<style scoped>
.header-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.metrics-strip {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 20px;
}

.metric-pill {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  padding: 12px 16px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.metric-label {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.metric-val {
  font-size: 16px;
  color: var(--ink-primary);
}

.metric-val--red {
  color: var(--vermilion);
}

.metric-val--jade {
  color: var(--jade);
}

.workbench-grid {
  display: grid;
  grid-template-columns: 1fr 1.15fr;
  gap: 22px;
  align-items: start;
}

.right-col {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.q-strip-card {
  padding: 14px 16px;
}

.q-strip-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.filter-pills {
  display: inline-flex;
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
  gap: 10px;
  margin-bottom: 14px;
}

.detail-badges {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.detail-ops {
  display: flex;
  align-items: center;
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
  background: #F5F7FA;
  border-left: 3px solid var(--brand-indigo);
  border-radius: 0 8px 8px 0;
  font-size: 13.5px;
}

.ans-label {
  font-weight: 600;
  color: var(--brand-indigo);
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
  gap: 6px;
  border-bottom: 1px solid var(--border-hairline);
  padding-bottom: 10px;
}

.sub-tabs button {
  display: inline-flex;
  align-items: center;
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
  background: #FCF9F2;
  border: 1px solid #EBE2CE;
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

.correct-placeholder {
  padding: 28px 18px;
  text-align: center;
  color: var(--ink-muted);
  background: var(--bg-surface-muted);
  border-radius: var(--radius-md);
  font-size: 13.5px;
}

@media (max-width: 1180px) {
  .metrics-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .workbench-grid {
    grid-template-columns: 1fr;
  }
}
</style>
