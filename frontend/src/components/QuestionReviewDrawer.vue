<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { toast } from 'vue-sonner'
import { Check, ChevronDown, ChevronUp, RefreshCw, RotateCcw, Sparkles } from 'lucide-vue-next'
import { api } from '@/api/client'
import { releaseViewport, useViewport } from '@/composables/useViewport'
import { useQuestionCorrectionDraft } from '@/composables/useQuestionCorrectionDraft'
import type { MarkType, QuestionItem } from '@/types/domain'
import MathText from './MathText.vue'

const props = defineProps<{
  modelValue: boolean
  question: QuestionItem | null
  pageImageUrl?: string | null
  reanalyzing?: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [val: boolean]
  saved: [updated: QuestionItem]
  savedAndReanalyze: [updated: QuestionItem]
}>()

const saving = ref(false)
const showCrop = ref(true)
const { isMobile } = useViewport()
onBeforeUnmount(() => {
  cropSeq += 1
  releaseViewport()
})
const cropReady = ref(false)
const cropCanvasRef = ref<HTMLCanvasElement | null>(null)
const stemInputRef = ref<{ textarea?: HTMLTextAreaElement | null } | null>(null)
const answerInputRef = ref<{ textarea?: HTMLTextAreaElement | null } | null>(null)
const activeField = ref<'stem' | 'answerText'>('stem')

interface MathSnippet {
  label: string
  snippet: string
  title: string
}

const MATH_SNIPPETS: MathSnippet[] = [
  { label: 'a/b', snippet: String.raw`$\frac{a}{b}$`, title: '分数' },
  { label: '√x', snippet: String.raw`$\sqrt{x}$`, title: '根号' },
  { label: 'x²', snippet: '$x^{2}$', title: '上标' },
  { label: 'x₁', snippet: '$x_{1}$', title: '下标' },
  { label: '∫', snippet: String.raw`$\int_{a}^{b}$`, title: '定积分' },
  { label: '∂', snippet: String.raw`$\partial$`, title: '偏导' },
  { label: '∇', snippet: String.raw`$\nabla$`, title: '梯度' },
  { label: '⃗v', snippet: String.raw`$\vec{n}$`, title: '向量' },
  { label: '±', snippet: String.raw`$\pm$`, title: '正负号' },
  { label: '×', snippet: String.raw`$\times$`, title: '乘号' },
  { label: '·', snippet: String.raw`$\cdot$`, title: '点乘' },
  { label: '≤', snippet: String.raw`$\le$`, title: '小于等于' },
  { label: '≥', snippet: String.raw`$\ge$`, title: '大于等于' },
  { label: '≠', snippet: String.raw`$\ne$`, title: '不等于' },
  { label: '∞', snippet: String.raw`$\infty$`, title: '无穷' },
  { label: 'π', snippet: String.raw`$\pi$`, title: '圆周率 π' },
  { label: 'θ', snippet: String.raw`$\theta$`, title: '希腊字母 θ' },
  { label: 'α', snippet: String.raw`$\alpha$`, title: '希腊字母 α' },
  { label: 'Δ', snippet: String.raw`$\Delta$`, title: '增量 Δ' },
  { label: 'Ω', snippet: String.raw`$\Omega$`, title: '区域/欧姆 Ω' },
  { label: '⇒', snippet: String.raw`$\Rightarrow$`, title: '推出' }
]

const form = useQuestionCorrectionDraft(() => props.question, () => props.modelValue)

const hasVlmCandidate = computed(() =>
  Boolean(props.question?.vlmCandidateStem || props.question?.vlmCandidateAnswer)
)

const reviewReasonLabel = computed(() => {
  const q = props.question
  if (!q) return ''
  const ratio = q.vlmEditRatio != null ? `（差异 ${(q.vlmEditRatio * 100).toFixed(0)}%）` : ''
  switch (q.reviewReason) {
    case 'vlm_conflict':
      return `OCR / VLM 识别冲突${ratio}`
    case 'vlm_formula_conflict':
      return `公式已优先采纳 VLM${ratio} · 待人工确认`
    case 'vlm_failed':
      return '视觉模型复核超时/失败'
    case 'low_confidence':
      return 'OCR 置信度偏低'
    default:
      return q.needsReview ? '建议人工核对' : ''
  }
})

let cropSeq = 0

async function renderCropPreview() {
  const seq = ++cropSeq
  cropReady.value = false
  if (!props.modelValue || !showCrop.value || !props.pageImageUrl || !props.question?.bbox) {
    return
  }
  await nextTick()
  if (seq !== cropSeq || !props.modelValue) return
  const canvas = cropCanvasRef.value
  const bbox = props.question.bbox
  if (!canvas || bbox.w <= 0 || bbox.h <= 0) return

  const img = new Image()
  img.onload = () => {
    if (seq !== cropSeq || !props.modelValue) return
    const natW = img.naturalWidth || img.width
    const natH = img.naturalHeight || img.height
    if (!natW || !natH) return
    const padX = Math.min(0.03, bbox.x)
    const padY = Math.min(0.025, bbox.y)
    const nx = Math.max(0, bbox.x - padX)
    const ny = Math.max(0, bbox.y - padY)
    const nw = Math.min(1 - nx, bbox.w + padX * 2)
    const nh = Math.min(1 - ny, bbox.h + padY * 2)

    const sx = Math.floor(nx * natW)
    const sy = Math.floor(ny * natH)
    const sw = Math.max(12, Math.floor(nw * natW))
    const sh = Math.max(12, Math.floor(nh * natH))

    const targetW = Math.min(580, sw)
    const targetH = Math.max(48, Math.round((sh / sw) * targetW))
    canvas.width = targetW
    canvas.height = targetH
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    ctx.clearRect(0, 0, targetW, targetH)
    ctx.drawImage(img, sx, sy, sw, sh, 0, 0, targetW, targetH)
    cropReady.value = true
  }
  img.onerror = () => {
    if (seq !== cropSeq) return
    cropReady.value = false
  }
  img.src = props.pageImageUrl
}

watch(
  [() => props.question, () => props.modelValue, () => props.pageImageUrl, showCrop],
  () => { void renderCropPreview() },
  { immediate: true }
)

function restoreOriginal() {
  if (!props.question) return
  form.stem = props.question.originalStem
  form.answerText = props.question.originalAnswer
}

function adoptOcrVersion() {
  if (!props.question) return
  form.stem = props.question.originalStem || props.question.stem
  if (props.question.originalAnswer != null) {
    form.answerText = props.question.originalAnswer
  }
  toast.info('已填入本地 OCR 原文，可继续在下方编辑微调')
}

function adoptVlmVersion() {
  if (!props.question) return
  if (props.question.vlmCandidateStem) {
    form.stem = props.question.vlmCandidateStem
  }
  if (props.question.vlmCandidateAnswer) {
    form.answerText = props.question.vlmCandidateAnswer
  }
  toast.info('已填入视觉模型 VLM 候选，可继续在下方编辑微调')
}

function insertMathSnippet(snippet: string) {
  const field = activeField.value
  const inputWrapper = field === 'stem' ? stemInputRef.value : answerInputRef.value
  const textarea = inputWrapper?.textarea ?? null
  const current = form[field] || ''

  if (textarea && typeof textarea.selectionStart === 'number' && typeof textarea.selectionEnd === 'number') {
    const start = textarea.selectionStart
    const end = textarea.selectionEnd
    form[field] = current.slice(0, start) + snippet + current.slice(end)
    void nextTick(() => {
      textarea.focus()
      const caret = start + snippet.length
      textarea.setSelectionRange(caret, caret)
    })
  } else {
    form[field] = current + snippet
  }
}

function handleMarkChange(val: string | number | boolean | undefined) {
  if (!props.question || typeof val !== 'string') return
  const full = props.question.fullScore ?? 0
  if (val === 'correct') form.score = full
  else if (val === 'half') form.score = Math.round(full * 5) / 10
  else if (val === 'wrong') form.score = 0
  else if (val === 'none') form.score = null
}

async function handleSave(andReanalyze = false) {
  if (!props.question) return
  saving.value = true
  try {
    const updated = await api.patchQuestion(props.question.id, {
      stem: form.stem,
      answerText: form.answerText,
      markType: form.markType,
      score: form.score
    })
    emit('saved', updated)
    if (andReanalyze) {
      emit('savedAndReanalyze', updated)
    } else {
      toast.success('校对已留档保存，原始 OCR 文本已自动保留；可点击「免 OCR 重新归因」更新诊断')
    }
    emit('update:modelValue', false)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '保存失败')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    append-to-body
    :direction="isMobile ? 'btt' : 'rtl'"
    :size="isMobile ? '90vh' : 'min(96vw, 660px)'"
    title="人工校对与双候选仲裁"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="question" class="review-form">
      <div class="meta-bar num-tabular">
        <span>第 {{ question.qid }} 题</span>
        <span>来源：{{ question.source }}</span>
        <span>OCR 置信度：{{ (question.ocrConfidence * 100).toFixed(1) }}%</span>
        <span v-if="reviewReasonLabel" class="reason-pill">{{ reviewReasonLabel }}</span>
      </div>

      <!-- 原卷局部裁图对照 -->
      <section v-if="pageImageUrl" class="crop-section">
        <div class="section-head">
          <span class="section-title">原卷局部对照图</span>
          <button type="button" class="link-btn" @click="showCrop = !showCrop">
            <component :is="showCrop ? ChevronUp : ChevronDown" :size="14" />
            {{ showCrop ? '收起原图' : '展开原图' }}
          </button>
        </div>
        <div v-show="showCrop" class="crop-frame">
          <canvas ref="cropCanvasRef" class="crop-canvas" :class="{ hidden: !cropReady }" />
          <div v-if="!cropReady" class="crop-empty">正在加载原卷局部区域…</div>
        </div>
      </section>

      <!-- OCR vs VLM 双候选对照 -->
      <section v-if="hasVlmCandidate" class="candidate-section">
        <div class="section-head">
          <span class="section-title">双通道识别对照（点击一键填入下方编辑框）</span>
        </div>
        <div class="candidate-grid">
          <article class="candidate-card candidate-card--ocr">
            <header class="candidate-head">
              <span class="candidate-label">本地 OCR 原文</span>
              <el-button size="small" plain @click="adoptOcrVersion">采用 OCR 版</el-button>
            </header>
            <div class="candidate-body">
              <div class="candidate-field-tag">题干</div>
              <MathText :content="question.originalStem || question.stem" block />
              <template v-if="question.originalAnswer">
                <div class="candidate-field-tag">作答</div>
                <MathText :content="question.originalAnswer" block />
              </template>
            </div>
          </article>

          <article class="candidate-card candidate-card--vlm">
            <header class="candidate-head">
              <span class="candidate-label">
                <Sparkles :size="13" />视觉模型 VLM 候选
              </span>
              <el-button size="small" type="primary" plain @click="adoptVlmVersion">采纳 VLM 版</el-button>
            </header>
            <div class="candidate-body">
              <template v-if="question.vlmCandidateStem">
                <div class="candidate-field-tag">题干</div>
                <MathText :content="question.vlmCandidateStem" block />
              </template>
              <template v-if="question.vlmCandidateAnswer">
                <div class="candidate-field-tag">作答</div>
                <MathText :content="question.vlmCandidateAnswer" block />
              </template>
            </div>
          </article>
        </div>
      </section>

      <!-- 常用符号快捷栏（点选插入到当前焦点框，下方 KaTeX 实时渲染） -->
      <section class="symbol-toolbar" aria-label="常用公式与符号快捷插入">
        <div class="symbol-toolbar__head">
          <span class="symbol-toolbar__title">常用公式符号</span>
          <span class="symbol-toolbar__target">
            当前插入：{{ activeField === 'stem' ? '题干文本框' : '学生作答文本框' }}
          </span>
        </div>
        <div class="symbol-toolbar__chips">
          <button
            v-for="item in MATH_SNIPPETS"
            :key="item.label"
            type="button"
            class="symbol-chip"
            :title="`${item.title} (${item.snippet})`"
            @mousedown.prevent
            @click="insertMathSnippet(item.snippet)"
          >
            {{ item.label }}
          </button>
        </div>
      </section>

      <!-- 自由编辑区 -->
      <div class="field-block">
        <div class="field-head">
          <label>题干文本（支持自由修改与 LaTeX <code>$...$</code> 实时预览）</label>
          <div class="field-tools">
            <button
              v-if="question.vlmCandidateStem"
              type="button"
              class="link-btn"
              @click="form.stem = question.vlmCandidateStem"
            >
              <Sparkles :size="12" />填入 VLM 题干
            </button>
            <button type="button" class="link-btn" @click="restoreOriginal">
              <RotateCcw :size="13" />恢复原始 OCR
            </button>
          </div>
        </div>
        <el-input
          ref="stemInputRef"
          v-model="form.stem"
          type="textarea"
          :rows="4"
          placeholder="可直接编辑题干文字或 LaTeX 公式"
          @focus="activeField = 'stem'"
        />
        <div class="preview-box">
          <div class="preview-label">KaTeX 实时预览</div>
          <MathText :content="form.stem" block />
        </div>
      </div>

      <div class="field-block">
        <div class="field-head">
          <label>学生作答文本</label>
          <div class="field-tools">
            <button
              v-if="question.vlmCandidateAnswer"
              type="button"
              class="link-btn"
              @click="form.answerText = question.vlmCandidateAnswer"
            >
              <Sparkles :size="12" />填入 VLM 作答
            </button>
          </div>
        </div>
        <el-input
          ref="answerInputRef"
          v-model="form.answerText"
          type="textarea"
          :rows="3"
          placeholder="可直接修改或补录学生作答过程"
          @focus="activeField = 'answerText'"
        />
        <div v-if="form.answerText" class="preview-box">
          <div class="preview-label">作答实时预览</div>
          <MathText :content="form.answerText" block />
        </div>
        <div class="orig-diff">
          <span>原始留档：</span>
          <MathText v-if="question.originalAnswer" :content="question.originalAnswer" />
          <span v-else>（空）</span>
        </div>
      </div>

      <div class="score-row">
        <div class="field-block" style="flex: 1">
          <label>批改状态（黑白卷可手动标注）</label>
          <el-radio-group v-model="form.markType" style="margin-top: 6px" @change="handleMarkChange">
            <el-radio-button value="correct">正确</el-radio-button>
            <el-radio-button value="half">半对</el-radio-button>
            <el-radio-button value="wrong">错误</el-radio-button>
            <el-radio-button value="none">未批</el-radio-button>
          </el-radio-group>
        </div>
        <div class="field-block" style="width: 140px">
          <label>得分 / {{ question.fullScore }}</label>
          <el-input-number
            v-model="form.score"
            :min="0"
            :max="question.fullScore"
            :step="0.5"
            style="width: 100%; margin-top: 6px"
          />
        </div>
      </div>

      <div class="actions">
        <el-button @click="emit('update:modelValue', false)">取消</el-button>
        <el-button :loading="saving" @click="handleSave(false)">
          <Check :size="15" style="margin-right: 5px" />保存校对留档
        </el-button>
        <el-button type="primary" :loading="saving || reanalyzing" @click="handleSave(true)">
          <RefreshCw :size="14" style="margin-right: 5px" />保存并免 OCR 重算归因
        </el-button>
      </div>
    </div>
  </el-drawer>
</template>

<style scoped>
.review-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.meta-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 14px;
  font-size: 12px;
  color: var(--ink-muted);
  padding: 9px 12px;
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
}

.reason-pill {
  margin-left: auto;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--amber, #b54708);
  background: rgba(245, 183, 49, 0.16);
  border: 1px solid rgba(245, 183, 49, 0.36);
}

.section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}

.section-title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.crop-frame {
  padding: 8px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 56px;
  overflow: hidden;
}

.crop-canvas {
  max-width: 100%;
  height: auto;
  border-radius: 4px;
  display: block;
}

.crop-canvas.hidden {
  display: none;
}

.crop-empty {
  font-size: 12px;
  color: var(--ink-subtle);
}

.candidate-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

@media (max-width: 600px) {
  .candidate-grid {
    grid-template-columns: 1fr;
  }
}

.candidate-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
}

.candidate-card--vlm {
  border-color: rgba(79, 70, 229, 0.28);
  background: var(--bg-canvas);
}

.candidate-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.candidate-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
}

.candidate-body {
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--ink-secondary);
  display: flex;
  flex-direction: column;
  gap: 4px;
  word-break: break-word;
}

.candidate-field-tag {
  font-size: 11px;
  color: var(--ink-subtle);
}

.symbol-toolbar {
  padding: 8px 10px;
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.symbol-toolbar__head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.symbol-toolbar__title {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.symbol-toolbar__target {
  font-size: 11px;
  color: var(--ink-subtle);
}

.symbol-toolbar__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.symbol-chip {
  padding: 4px 9px;
  min-height: 32px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  color: var(--ink-primary);
  font-size: 12px;
  line-height: 1.5;
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease;
}

.symbol-chip:hover {
  border-color: var(--brand-indigo);
  color: var(--brand-indigo);
}

.field-block {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.field-tools {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}

label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.link-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: none;
  background: transparent;
  color: var(--brand-indigo);
  font-size: 12px;
  cursor: pointer;
}

.preview-box {
  padding: 10px 12px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
}

.preview-label {
  font-size: 11px;
  color: var(--ink-subtle);
  margin-bottom: 4px;
}

.orig-diff {
  font-size: 11.5px;
  color: var(--ink-muted);
  background: var(--bg-surface-muted);
  padding: 6px 10px;
  border-radius: 6px;
}

.score-row {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  flex-wrap: wrap;
}

.actions {
  display: flex;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 8px;
  padding-top: 10px;
  border-top: 1px solid var(--border-hairline);
}
</style>
