<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Download, Printer } from 'lucide-vue-next'
import { toast } from 'vue-sonner'
import { api } from '@/api/client'
import { isNativeApp } from '@/utils/nativeBridge'
import type { KnowledgeChunkDetail, ParseTaskItem, QuestionItem, TaskAnalysisBundle, VariantQuestionItem } from '@/types/domain'
import MathText from '@/components/MathText.vue'
import { sanitizeProfileNarrative } from '@/utils/displayLabels'

const route = useRoute()
const router = useRouter()
const taskId = computed<number | null>(() => {
  const n = Number(route.params.taskId)
  return Number.isFinite(n) && n > 0 ? n : null
})

const backTarget = computed(() => (taskId.value ? `/task/${taskId.value}` : '/history'))

const loading = ref(true)
const loadError = ref('')
const task = ref<ParseTaskItem | null>(null)
const questions = ref<QuestionItem[]>([])
const analysis = ref<TaskAnalysisBundle | null>(null)
const variants = ref<VariantQuestionItem[]>([])
const referencedChunks = ref<KnowledgeChunkDetail[]>([])

const wrongQuestions = computed(() => questions.value.filter((q) => q.markType === 'wrong' || q.markType === 'half'))

const effectiveWeakPoints = computed(() => {
  const fromAnalysis = analysis.value?.weakPoints || []
  if (fromAnalysis.length) return fromAnalysis
  const derived = new Map<
    string,
    { kpCode: string; kpName: string; chapter: string; mastery: number | null; examWeight: number | null; rootCauseName?: string }
  >()
  for (const q of wrongQuestions.value) {
    const qa = getAnalysis(q.id)
    const rootName = qa?.rootCauseChain?.length
      ? [...qa.rootCauseChain].sort((a, b) => b.depth - a.depth)[0]?.name
      : undefined
    for (const kp of q.knowledgePoints || []) {
      if (!derived.has(kp.kpCode)) {
        derived.set(kp.kpCode, {
          kpCode: kp.kpCode,
          kpName: kp.kpName || kp.kpCode,
          chapter: task.value?.subjectName || '对应学科章节',
          mastery: null,
          examWeight: null,
          rootCauseName: rootName
        })
      }
    }
  }
  return Array.from(derived.values())
})

function hasDistinctAdvice(qa: { diagnosticAdvice?: string; claims?: Array<{ text: string }> } | null): boolean {
  const adv = (qa?.diagnosticAdvice || '').trim()
  if (!adv) return false
  return !(qa?.claims || []).some((c) => c.text.trim() === adv)
}

function getAnalysis(qId: number) {
  return analysis.value?.questionAnalyses.find((a) => a.questionId === qId) || null
}

function getVariants(qId: number) {
  return variants.value.filter((v) => v.questionId === qId)
}

function backToPaper(questionId: number) {
  if (!taskId.value) return
  router.push({ name: 'task-detail', params: { id: taskId.value }, query: { q: String(questionId) } })
}

const nativeApp = isNativeApp()
const exportingPdf = ref(false)

async function handlePrint() {
  if (!nativeApp) {
    window.print()
    return
  }
  if (!taskId.value || exportingPdf.value) return
  exportingPdf.value = true
  try {
    const md = await api.exportTaskMarkdown(taskId.value)
    if (typeof navigator !== 'undefined' && typeof navigator.share === 'function') {
      await navigator.share({
        title: `${task.value?.fileName || '试卷'}诊断报告`,
        text: md.slice(0, 3500)
      })
      toast.success('已调起系统分享诊断报告')
    } else if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(md)
      toast.success('已复制完整 Markdown 诊断报告到剪贴板（电脑端可一键导出打印级 PDF）')
    } else {
      toast.info('请在电脑浏览器打开本报告页以导出打印级矢量 PDF')
    }
  } catch (err) {
    if (err instanceof Error && err.name === 'AbortError') return
    toast.error(err instanceof Error ? err.message : '分享/导出失败')
  } finally {
    exportingPdf.value = false
  }
}

let loadSeq = 0

async function loadReport(id: number | null) {
  const seq = ++loadSeq
  loading.value = true
  loadError.value = ''
  task.value = null
  questions.value = []
  analysis.value = null
  variants.value = []
  referencedChunks.value = []
  if (!id) {
    loadError.value = '无效的任务编号，请从历史试卷台账重新进入。'
    loading.value = false
    return
  }
  try {
    const [t, qs, an, vs] = await Promise.all([
      api.getTask(id),
      api.getTaskQuestions(id),
      api.getTaskAnalysis(id),
      api.getTaskVariants(id)
    ])
    if (seq !== loadSeq) return
    task.value = t
    questions.value = qs
    analysis.value = an
    variants.value = vs

    const codes = new Set<string>()
    an.questionAnalyses.forEach((qa) => qa.claims.forEach((c) => c.chunkCodes.forEach((code) => codes.add(code))))
    const settled = await Promise.allSettled(Array.from(codes).map((c) => api.getChunkDetail(c)))
    if (seq !== loadSeq) return
    referencedChunks.value = settled
      .filter((r): r is PromiseFulfilledResult<KnowledgeChunkDetail> => r.status === 'fulfilled')
      .map((r) => r.value)
  } catch (err) {
    if (seq === loadSeq) {
      loadError.value = err instanceof Error ? err.message : '报告加载失败'
    }
  } finally {
    if (seq === loadSeq) {
      loading.value = false
    }
  }
}

watch(taskId, (id) => {
  void loadReport(id)
}, { immediate: true })
</script>

<template>
  <div class="report-backdrop" v-loading="loading">
    <!-- 仅屏幕可见的打印操作栏 -->
    <div class="print-toolbar no-print">
      <button type="button" class="tb-btn" @click="router.push(backTarget)">
        <ArrowLeft :size="15" />返回试卷归因台
      </button>
      <div class="tb-hint">
        {{ nativeApp ? '移动端适配版 · 支持系统分享或在电脑端打印矢量 PDF' : '朴素黑白版式 · 原生 KaTeX 公式 · 打印建议选「A4 / 无页眉页脚」' }}
      </div>
      <button type="button" class="tb-btn tb-btn--primary" :disabled="exportingPdf" @click="handlePrint">
        <Download v-if="nativeApp" :size="15" />
        <Printer v-else :size="15" />
        {{ nativeApp ? (exportingPdf ? '准备中…' : '分享 / 导出报告') : '打印 / 导出矢量 PDF' }}
      </button>
    </div>

    <!-- 报告不存在时的兜底 -->
    <div v-if="!loading && !task" class="report-empty">
      <div class="report-empty__title">这份报告暂时打不开</div>
      <p class="report-empty__desc">{{ loadError || '任务不存在，可能已被清理。' }}</p>
      <button type="button" class="tb-btn tb-btn--primary" @click="router.push('/history')">返回历史台账</button>
    </div>

    <!-- A4 纸面主体（严守朴素黑白、宽松留白规范） -->
    <article v-if="task && analysis" class="a4-sheet">
      <header class="sheet-header">
        <div class="sheet-org">知阅启思 · {{ task.subjectName || '多学科' }}多模态课程试卷诊断报告</div>
        <h1 class="sheet-title">{{ task.fileName }}</h1>
        <div class="sheet-meta num-tabular">
          <span>任务编号：{{ task.taskNo }}</span>
          <span>生成日期：{{ task.finishedAt || task.createdAt }}</span>
          <span>诊断依据：学科知识库双校验</span>
        </div>
      </header>

      <section class="sheet-section">
        <h2>一、整卷诊断综述与可验证指标</h2>
        <p class="prose">{{ analysis.summary }}</p>
        <div class="bw-table-wrap">
        <table class="bw-table num-tabular">
          <thead>
            <tr>
              <th>薄弱知识点</th>
              <th>所属章节</th>
              <th>当前掌握度</th>
              <th>考纲权重</th>
              <th>先修回溯根因</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="w in effectiveWeakPoints" :key="w.kpCode">
              <td>{{ w.kpName }}</td>
              <td>{{ w.chapter }}</td>
              <td>{{ w.mastery != null ? `${Math.round(w.mastery * 100)}%` : '待更新' }}</td>
              <td>{{ w.examWeight != null ? w.examWeight.toFixed(2) : '—' }}</td>
              <td>{{ w.rootCauseName || '—' }}</td>
            </tr>
            <tr v-if="!effectiveWeakPoints.length">
              <td colspan="5" class="bw-empty">
                {{
                  wrongQuestions.length
                    ? '本卷错题尚未绑定细粒度考点，可在归因台人工校对后重新归因。'
                    : '本卷暂无薄弱知识点：题目尚未批改或全部答对，批改后自动回流。'
                }}
              </td>
            </tr>
          </tbody>
        </table>
        </div>
        <p class="metrics-footnote num-tabular">
          校验审计：VLM 低置信复核触发率 {{ (analysis.vlmTriggerRate * 100).toFixed(1) }}%，
          引用 ID 违规率 {{ (analysis.citationViolationRate * 100).toFixed(1) }}%，
          二次校验降级拒答率 {{ (analysis.refusalRate * 100).toFixed(1) }}%。
        </p>
      </section>

      <section class="sheet-section">
        <h2>二、错题归因、先修根因链与变式巩固</h2>
        <p v-if="!wrongQuestions.length" class="prose bw-empty">
          本卷没有判定为错误的题目（尚未批改或全部答对），因此不生成错因归因与变式巩固。
        </p>
        <div v-for="q in wrongQuestions" :key="q.id" class="q-report-block">
          <h3>
            第 {{ q.qid }} 题（{{ getAnalysis(q.id)?.errorType || '待确认' }} · {{ q.score != null ? `得分 ${q.score} / ${q.fullScore}` : '未批改' }}）
            <button type="button" class="back-to-paper" @click="backToPaper(q.id)">回到原卷 ↗</button>
          </h3>
          <div class="q-line"><strong>原题：</strong><MathText :content="q.stem" /></div>
          <div class="q-line">
            <strong>原卷作答：</strong>
            <MathText v-if="q.answerText && q.answerText.trim()" :content="q.answerText" />
            <span v-else class="bw-empty">未检出作答</span>
          </div>

          <template v-if="getAnalysis(q.id)">
            <div v-if="hasDistinctAdvice(getAnalysis(q.id))" class="q-line">
              <strong>诊断建议：</strong><MathText :content="getAnalysis(q.id)!.diagnosticAdvice" />
            </div>
            <ul class="claim-ul">
              <li v-for="c in getAnalysis(q.id)!.claims" :key="c.claimId">
                <MathText :content="c.text" />
                <span class="cite-inline">[{{ c.chunkCodes.join(', ') }} · sim={{ c.supportSim.toFixed(2) }}]</span>
              </li>
            </ul>
            <div v-if="getAnalysis(q.id)!.rootCauseChain.length" class="q-line">
              <strong>先修根因路径：</strong>
              {{
                [...getAnalysis(q.id)!.rootCauseChain]
                  .sort((a, b) => b.depth - a.depth)
                  .map((n) => `${n.name}(${Math.round(n.mastery * 100)}%)`)
                  .join(' → ')
              }}
            </div>
          </template>

          <div v-if="getVariants(q.id).length" class="variant-sub">
            <div class="variant-sub-title">同考点巩固变式题：</div>
            <ol class="variant-ol">
              <li v-for="v in getVariants(q.id)" :key="v.id">
                <MathText :content="v.stem" />
                <div class="variant-ans">参考答案：<MathText :content="v.answer" /></div>
              </li>
            </ol>
          </div>
        </div>
      </section>

      <section v-if="referencedChunks.length" class="sheet-section">
        <h2>三、引用课标知识卡片附录</h2>
        <div v-for="(ch, idx) in referencedChunks" :key="ch.chunkCode" class="chunk-appendix">
          <div class="chunk-title">
            {{ idx + 1 }}. {{ sanitizeProfileNarrative(ch.kpName) }}<template v-if="ch.chapter && ch.chapter !== '对应学科章节'">（{{ sanitizeProfileNarrative(ch.chapter) }}）</template>
          </div>
          <div class="chunk-body"><MathText :content="sanitizeProfileNarrative(ch.content)" /></div>
          <div class="chunk-src">出处：{{ sanitizeProfileNarrative(ch.source) }} ｜ {{ sanitizeProfileNarrative(ch.curriculumRef) }}</div>
        </div>
      </section>
    </article>
  </div>
</template>

<style scoped>
.report-backdrop {
  min-height: 100vh;
  background: #ECEAE3;
  padding: 24px 16px 64px;
}

.print-toolbar {
  max-width: 210mm;
  margin: 0 auto 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 16px;
  background: #FFFFFF;
  border: 1px solid #D5D0C5;
  border-radius: 10px;
}

.tb-hint {
  font-size: 12px;
  color: #5B6470;
}

.tb-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 14px;
  border-radius: 7px;
  border: 1px solid #CFD5DD;
  background: #FFFFFF;
  color: #17181A;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
}

.tb-btn--primary {
  background: #17181A;
  border-color: #17181A;
  color: #FFFFFF;
}

.a4-sheet {
  max-width: 210mm;
  margin: 0 auto;
  background: #FFFFFF;
  color: #111111;
  padding: 22mm 22mm 24mm;
  box-shadow: 0 8px 30px rgba(0, 0, 0, 0.08);
  font-family: "SimSun", "Source Han Serif SC", serif;
  line-height: 1.9;
}

.sheet-header {
  border-bottom: 2px solid #111111;
  padding-bottom: 14px;
  margin-bottom: 22px;
}

.sheet-org {
  font-family: "Microsoft YaHei", sans-serif;
  font-size: 12px;
  letter-spacing: 0.12em;
  color: #444444;
  margin-bottom: 6px;
}

.sheet-title {
  font-family: "Microsoft YaHei", "SimHei", sans-serif;
  font-size: 22px;
  font-weight: 700;
  margin: 0 0 10px;
  line-height: 1.35;
}

.sheet-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 22px;
  font-size: 11.5px;
  color: #333333;
  font-family: "Microsoft YaHei", sans-serif;
}

.sheet-section {
  margin-bottom: 26px;
}

.sheet-section h2 {
  font-family: "Microsoft YaHei", "SimHei", sans-serif;
  font-size: 16px;
  font-weight: 700;
  margin: 0 0 12px;
  padding-bottom: 5px;
  border-bottom: 1px solid #222222;
}

.prose {
  margin: 0 0 14px;
  font-size: 13.5px;
  text-align: justify;
}

.bw-table-wrap {
  width: 100%;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  margin-bottom: 10px;
}

.bw-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
  margin-bottom: 0;
}

.bw-table th,
.bw-table td {
  border: 1px solid #222222;
  padding: 6px 10px;
  text-align: left;
}

.bw-table th {
  font-family: "Microsoft YaHei", sans-serif;
  font-weight: 700;
  background: #F5F5F5;
  white-space: nowrap;
}

.bw-table td.bw-empty {
  color: #666666;
  text-align: center;
  padding: 10px;
}

.bw-empty {
  color: #666666;
}

.metrics-footnote {
  font-size: 11.5px;
  color: #444444;
  margin: 6px 0 0;
}

.q-report-block {
  padding: 12px 0 16px;
  border-bottom: 1px solid #CCCCCC;
  break-inside: avoid;
}

.q-report-block h3 {
  font-family: "Microsoft YaHei", "SimHei", sans-serif;
  font-size: 14px;
  margin: 0 0 8px;
}

.q-line {
  font-size: 13px;
  margin: 5px 0;
}

.claim-ul {
  margin: 6px 0 8px;
  padding-left: 20px;
  font-size: 13px;
}

.cite-inline {
  font-family: Consolas, monospace;
  font-size: 11px;
  margin-left: 6px;
  color: #333333;
}

.back-to-paper {
  margin-left: 10px;
  padding: 1px 8px;
  border: 1px solid #1D3B63;
  border-radius: 999px;
  background: transparent;
  color: #1D3B63;
  font-size: 11px;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.back-to-paper:hover {
  background: #1D3B63;
  color: #FFFFFF;
}

.variant-sub {
  margin-top: 8px;
  padding-left: 12px;
  border-left: 2px solid #222222;
}

.variant-sub-title {
  font-family: "Microsoft YaHei", sans-serif;
  font-size: 12.5px;
  font-weight: 700;
}

.variant-ol {
  margin: 4px 0 0;
  padding-left: 18px;
  font-size: 12.5px;
}

.variant-ans {
  font-size: 12px;
  color: #333333;
}

.chunk-appendix {
  padding: 8px 0 10px;
  border-bottom: 1px dashed #BBBBBB;
  break-inside: avoid;
}

.chunk-title {
  font-family: "Microsoft YaHei", sans-serif;
  font-size: 13px;
  font-weight: 700;
}

.chunk-body {
  font-size: 12.5px;
  margin: 3px 0;
}

.chunk-src {
  font-size: 11px;
  color: #444444;
}

@media print {
  @page {
    size: A4 portrait;
    margin: 18mm 18mm 20mm;
  }
  .report-backdrop {
    background: #FFFFFF;
    padding: 0;
  }
  .a4-sheet {
    max-width: none;
    padding: 0;
    box-shadow: none;
  }
}

.report-empty {
  max-width: 420px;
  margin: 14vh auto 0;
  padding: 28px 30px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
  background: var(--bg-surface);
  text-align: center;
}
.report-empty__title {
  font-size: 17px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  margin-bottom: 8px;
}
.report-empty__desc {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin: 0 0 18px;
  line-height: 1.7;
}

@media (max-width: 640px) {
  .report-backdrop {
    padding: calc(10px + var(--safe-top, 0px)) 10px calc(40px + var(--safe-bottom, 0px));
  }
  .print-toolbar {
    flex-direction: column;
    align-items: stretch;
    gap: 8px;
    padding: 10px 12px;
    margin-bottom: 12px;
  }
  .tb-hint {
    white-space: normal;
    line-height: 1.5;
    font-size: 11.5px;
  }
  .tb-btn {
    justify-content: center;
  }
  .a4-sheet {
    max-width: 100%;
    padding: 16px 14px 24px;
    border-radius: 10px;
    line-height: 1.72;
    overflow-x: hidden;
  }
  .sheet-header {
    padding-bottom: 10px;
    margin-bottom: 16px;
  }
  .sheet-org {
    font-size: 11px;
    letter-spacing: 0.05em;
  }
  .sheet-title {
    font-size: 17px;
    word-break: break-word;
  }
  .sheet-meta {
    gap: 4px 12px;
    font-size: 11px;
  }
  .sheet-section {
    margin-bottom: 20px;
  }
  .sheet-section h2 {
    font-size: 14.5px;
  }
  .prose {
    font-size: 13px;
    text-align: left;
  }
  .bw-table {
    min-width: 480px;
    font-size: 11.5px;
  }
  .bw-table th,
  .bw-table td {
    padding: 5px 7px;
  }
  .q-report-block h3 {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    font-size: 13.5px;
    line-height: 1.5;
  }
  .back-to-paper {
    margin-left: 0;
  }
  .q-line,
  .claim-ul,
  .variant-ol,
  .chunk-title,
  .chunk-body,
  .chunk-src {
    overflow-wrap: anywhere;
    word-break: break-word;
  }
  .cite-inline {
    display: inline-block;
    margin-left: 0;
    font-size: 10.5px;
    word-break: break-all;
  }
  .a4-sheet :deep(.katex-display) {
    overflow-x: auto;
    overflow-y: hidden;
    max-width: 100%;
    padding: 2px 0;
  }
}
</style>
