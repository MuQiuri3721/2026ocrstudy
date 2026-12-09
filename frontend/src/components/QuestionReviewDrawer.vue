<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Check, RotateCcw } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { MarkType, QuestionItem } from '@/types/domain'
import MathText from './MathText.vue'

const props = defineProps<{
  modelValue: boolean
  question: QuestionItem | null
}>()

const emit = defineEmits<{
  'update:modelValue': [val: boolean]
  saved: [updated: QuestionItem]
}>()

const saving = ref(false)
const form = reactive<{
  stem: string
  answerText: string
  markType: MarkType
  score: number | null
}>({
  stem: '',
  answerText: '',
  markType: 'wrong',
  score: 0
})

watch(
  () => props.question,
  (q) => {
    if (!q) return
    form.stem = q.stem
    form.answerText = q.answerText
    form.markType = q.markType
    form.score = q.score
  },
  { immediate: true }
)

function restoreOriginal() {
  if (!props.question) return
  form.stem = props.question.originalStem
  form.answerText = props.question.originalAnswer
}

async function handleSave() {
  if (!props.question) return
  saving.value = true
  try {
    const updated = await api.patchQuestion(props.question.id, {
      stem: form.stem,
      answerText: form.answerText,
      markType: form.markType,
      score: form.score
    })
    ElMessage.success('校对已留档保存，原始 OCR 文本已自动保留；可点击「免 OCR 重新归因」更新诊断')
    emit('saved', updated)
    emit('update:modelValue', false)
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '保存失败')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    size="540px"
    title="人工校对与批改标注留档"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="question" class="review-form">
      <div class="meta-bar num-tabular">
        <span>第 {{ question.qid }} 题</span>
        <span>来源：{{ question.source }}</span>
        <span>OCR 置信度：{{ (question.ocrConfidence * 100).toFixed(1) }}%</span>
      </div>

      <div class="field-block">
        <div class="field-head">
          <label>题干文本（支持 LaTeX <code>$...$</code> 实时预览）</label>
          <button type="button" class="link-btn" @click="restoreOriginal">
            <RotateCcw :size="13" />恢复原始 OCR
          </button>
        </div>
        <el-input v-model="form.stem" type="textarea" :rows="4" />
        <div class="preview-box">
          <div class="preview-label">KaTeX 实时预览</div>
          <MathText :content="form.stem" block />
        </div>
      </div>

      <div class="field-block">
        <div class="field-head">
          <label>学生作答文本</label>
        </div>
        <el-input v-model="form.answerText" type="textarea" :rows="3" />
        <div class="orig-diff">原始留档：{{ question.originalAnswer }}</div>
      </div>

      <div class="score-row">
        <div class="field-block" style="flex: 1">
          <label>批改状态（黑白卷可手动标注）</label>
          <el-radio-group v-model="form.markType" style="margin-top: 6px">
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
        <el-button type="primary" :loading="saving" @click="handleSave">
          <Check :size="15" style="margin-right: 5px" />保存校对留档
        </el-button>
      </div>
    </div>
  </el-drawer>
</template>

<style scoped>
.review-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.meta-bar {
  display: flex;
  gap: 14px;
  font-size: 12px;
  color: var(--ink-muted);
  padding: 9px 12px;
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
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
}

.actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--border-hairline);
}
</style>
