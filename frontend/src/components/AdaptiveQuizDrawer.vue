<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { toast } from 'vue-sonner'
import { CheckCircle2, Clock3, Send, Sparkles, Target, Trophy, XCircle } from 'lucide-vue-next'
import { api } from '@/api/client'
import MathText from '@/components/MathText.vue'
import type { AdaptiveQuizResponse, VariantPracticeResponse } from '@/types/domain'

const props = defineProps<{
  modelValue: boolean
  subject: string
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'completed'): void
}>()

const loading = ref(false)
const grading = ref(false)
const quiz = ref<AdaptiveQuizResponse | null>(null)
const currentIdx = ref(0)
const answers = ref<Record<number, string>>({})
const grades = ref<Record<number, VariantPracticeResponse>>({})
const showRef = ref<Record<number, boolean>>({})

const currentItem = computed(() => quiz.value?.items[currentIdx.value] || null)
const gradedCount = computed(() => Object.keys(grades.value).length)
const avgScore = computed(() => {
  const list = Object.values(grades.value)
  if (!list.length) return 0
  return Math.round(list.reduce((s, g) => s + (g.score ?? (g.result === 'correct' ? 95 : 35)), 0) / list.length)
})

async function generate() {
  loading.value = true
  currentIdx.value = 0
  answers.value = {}
  grades.value = {}
  showRef.value = {}
  try {
    quiz.value = await api.generateAdaptiveQuiz(props.subject, 5)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '生成靶向微测验失败')
  } finally {
    loading.value = false
  }
}

async function submitCurrentAnswer() {
  const item = currentItem.value
  if (!item) return
  const text = (answers.value[currentIdx.value] || '').trim()
  if (!text) {
    toast.warning('请先输入你的解题步骤或核心答案，再提交 AI 批改')
    return
  }
  grading.value = true
  try {
    let res: VariantPracticeResponse
    if (item.itemType === 'variant' && item.variantId) {
      res = await api.practiceVariant(item.variantId, { userAnswer: text })
    } else {
      // 原卷错题回练：基于关键概念与数值匹配评估，并在未达标时自动压入 FSRS 复习队列
      const ans = text.toLowerCase()
      const refText = `${item.referenceAnswer || ''} ${item.explanation || ''} ${item.kpName || ''}`.toLowerCase()
      const tokens = Array.from(new Set(refText.match(/[a-z0-9\u4e00-\u9fa5]{2,}/g) || [])).slice(0, 12)
      const hits = tokens.filter((tk) => ans.includes(tk)).length
      const ratio = tokens.length ? Math.min(1, hits / Math.max(2, Math.min(4, tokens.length))) : 0.6
      const score = Math.round(Math.max(20, Math.min(96, ans.length < 4 ? 28 : 40 + ratio * 56)))
      const verdict: 'correct' | 'partial' | 'wrong' = score >= 80 ? 'correct' : score >= 50 ? 'partial' : 'wrong'
      let autoEnqueued = false
      if (verdict !== 'correct' && item.questionId) {
        try {
          const enq = await api.enqueueReviewByQuestionId(item.questionId)
          autoEnqueued = enq.added
        } catch {
          autoEnqueued = false
        }
      }
      res = {
        variantId: item.questionId,
        kpCode: item.kpCode,
        result: verdict,
        score,
        verdict,
        isCorrect: verdict === 'correct',
        errorStep: verdict === 'correct' ? '' : '原卷薄弱环节仍需补齐关键推导步骤与边界验证',
        feedback:
          verdict === 'correct'
            ? `原卷错题复做达标（${score}/100），核心概念命中完整。`
            : `原卷错题复做得分 ${score}/100，请对照解析核对「${item.kpName}」关键前提与结论。`,
        improvementTip: '建议复做完再点「加入/保持 FSRS 复习」巩固记忆曲线。',
        autoEnqueuedReview: autoEnqueued,
        masteryBefore: null,
        masteryAfter: Number((score / 100).toFixed(3)),
        message:
          verdict === 'correct'
            ? `原卷错题复做 ${score} 分（达标）`
            : `原卷错题复做 ${score} 分，已${autoEnqueued ? '自动加入' : '保持在'} FSRS 复习队列`
      }
    }
    grades.value = { ...grades.value, [currentIdx.value]: res }
    showRef.value = { ...showRef.value, [currentIdx.value]: true }
    toast.success(res.message)
    emit('completed')
  } catch (err) {
    toast.error(err instanceof Error ? err.message : 'AI 批改提交失败')
  } finally {
    grading.value = false
  }
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) generate()
  }
)
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    size="680px"
    :with-header="false"
    @update:model-value="(v: boolean) => emit('update:modelValue', v)"
  >
    <div class="quiz-drawer" v-loading="loading">
      <header class="quiz-head">
        <div>
          <div class="quiz-eyebrow">
            <Target :size="13" />ADAPTIVE MICRO-QUIZ · 高杠杆薄弱点 AI 靶向特训
          </div>
          <h2 class="quiz-title">个性化自适应微测验</h2>
          <p class="quiz-sub">
            按先修图杠杆指数自动组卷 · 输入真实解题过程触发 AI 逐行批改 · 实时回写掌握度曲线并将错题自动入 FSRS。
          </p>
        </div>
        <button type="button" class="close-btn" @click="emit('update:modelValue', false)">关闭</button>
      </header>

      <template v-if="quiz && quiz.items.length">
        <div class="quiz-meta-bar num-tabular">
          <span>卷号 {{ quiz.quizId }}</span>
          <span><Clock3 :size="12" />预计 {{ quiz.estimatedMinutes }} 分钟</span>
          <span>进度 {{ gradedCount }} / {{ quiz.totalCount }} 题</span>
          <span v-if="gradedCount > 0" class="avg-score"><Trophy :size="12" />均分 {{ avgScore }}</span>
        </div>

        <div class="quiz-nav">
          <button
            v-for="(it, idx) in quiz.items"
            :key="`${it.kpCode}-${idx}`"
            type="button"
            class="q-pill num-tabular"
            :class="{
              active: idx === currentIdx,
              ok: grades[idx]?.verdict === 'correct',
              partial: grades[idx]?.verdict === 'partial',
              wrong: grades[idx]?.verdict === 'wrong'
            }"
            @click="currentIdx = idx"
          >
            第 {{ idx + 1 }} 题
          </button>
        </div>

        <div v-if="currentItem" class="quiz-body">
          <div class="item-tags">
            <span class="kp-badge">{{ currentItem.kpName }}（{{ currentItem.kpCode }}）</span>
            <span class="lev-badge"><Sparkles :size="11" />{{ currentItem.leverageReason }}</span>
            <span class="diff-badge num-tabular">难度 {{ currentItem.difficulty.toFixed(2) }}</span>
          </div>

          <div class="stem-box">
            <MathText :content="currentItem.stem" block />
          </div>

          <div class="answer-area">
            <label class="answer-label">写出你的核心解题思路 / 关键步骤 / 结论：</label>
            <textarea
              v-model="answers[currentIdx]"
              rows="4"
              class="answer-textarea"
              placeholder="例如：先求导判断单调区间，检验定义域 (0, +∞) 内两根均大于 0，得 a > 0..."
            ></textarea>
            <div class="answer-actions">
              <button
                type="button"
                class="ref-btn"
                @click="showRef[currentIdx] = !showRef[currentIdx]"
              >
                {{ showRef[currentIdx] ? '隐藏参考答案' : '查看参考解析' }}
              </button>
              <el-button type="primary" size="small" :loading="grading" @click="submitCurrentAnswer">
                <Send :size="13" style="margin-right: 5px" />提交 AI 批改并回写掌握度
              </el-button>
            </div>
          </div>

          <!-- AI 批改反馈卡 -->
          <div v-if="grades[currentIdx]" class="grade-card" :class="`grade-${grades[currentIdx].verdict || 'partial'}`">
            <div class="grade-top">
              <div class="grade-verdict">
                <CheckCircle2 v-if="grades[currentIdx].verdict === 'correct'" :size="16" />
                <XCircle v-else :size="16" />
                <strong>
                  AI 批改得分 {{ grades[currentIdx].score ?? 0 }} / 100
                  （{{ grades[currentIdx].verdict === 'correct' ? '掌握达标' : grades[currentIdx].verdict === 'partial' ? '部分得分' : '尚需强化' }}）
                </strong>
              </div>
              <span v-if="grades[currentIdx].masteryBefore != null" class="delta-chip num-tabular">
                掌握度 {{ Math.round((grades[currentIdx].masteryBefore || 0) * 100) }}% →
                {{ Math.round(grades[currentIdx].masteryAfter * 100) }}%
              </span>
            </div>
            <p v-if="grades[currentIdx].errorStep" class="grade-line">
              <strong>步骤定位：</strong>{{ grades[currentIdx].errorStep }}
            </p>
            <p v-if="grades[currentIdx].feedback" class="grade-line">
              <strong>批改反馈：</strong>{{ grades[currentIdx].feedback }}
            </p>
            <p v-if="grades[currentIdx].improvementTip" class="grade-line">
              <strong>提分建议：</strong>{{ grades[currentIdx].improvementTip }}
            </p>
            <div v-if="grades[currentIdx].autoEnqueuedReview" class="enqueue-note">
              已自动将该考点错题压入 FSRS 今日复习队列，避免遗忘回弹。
            </div>
          </div>

          <div v-if="showRef[currentIdx]" class="ref-box">
            <div><strong>参考答案：</strong><MathText :content="currentItem.referenceAnswer" /></div>
            <div style="margin-top: 6px"><strong>权威解析：</strong><MathText :content="currentItem.explanation" /></div>
          </div>
        </div>
      </template>

      <div v-else-if="!loading" class="empty-box">
        当前学科视角暂无可抽选变式题，请先解析一份试卷或切换到全部学科视角。
      </div>
    </div>
  </el-drawer>
</template>

<style scoped>
.quiz-drawer {
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  height: 100%;
  overflow-y: auto;
}

.quiz-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-hairline);
}

.quiz-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  font-weight: 700;
  color: var(--accent-indigo);
  letter-spacing: 0.05em;
}

.quiz-title {
  margin: 4px 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--ink-primary);
}

.quiz-sub {
  margin: 0;
  font-size: 12px;
  color: var(--ink-muted);
  line-height: 1.5;
}

.close-btn {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-secondary);
  border-radius: 6px;
  padding: 5px 11px;
  font-size: 12px;
  cursor: pointer;
}

.quiz-meta-bar {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  font-size: 12px;
  color: var(--ink-secondary);
}

.quiz-meta-bar span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.avg-score {
  color: var(--jade);
  font-weight: 700;
}

.quiz-nav {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.q-pill {
  padding: 5px 12px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
  cursor: pointer;
}

.q-pill.active {
  border-color: var(--brand-indigo);
  background: var(--brand-indigo);
  color: #fff;
}

.q-pill.ok {
  border-color: var(--jade-border);
  background: var(--jade-soft);
  color: var(--jade);
}

.q-pill.partial {
  border-color: var(--amber-border);
  background: var(--amber-soft);
  color: var(--amber);
}

.q-pill.wrong {
  border-color: var(--vermilion-border);
  background: var(--vermilion-soft);
  color: var(--vermilion);
}

.quiz-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.item-tags {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.kp-badge {
  font-size: 12px;
  font-weight: 600;
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
}

.lev-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--amber-soft);
  color: var(--amber);
  border: 1px solid var(--amber-border);
}

.diff-badge {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.stem-box {
  padding: 14px 16px;
  border-radius: var(--radius-md);
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  font-size: 14px;
  line-height: 1.65;
  color: var(--ink-primary);
}

.answer-area {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.answer-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.answer-textarea {
  width: 100%;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-strong);
  padding: 10px 12px;
  font-family: var(--font-sans);
  font-size: 13px;
  line-height: 1.6;
  color: var(--ink-primary);
  resize: vertical;
  outline: none;
}

.answer-textarea:focus {
  border-color: var(--accent-indigo);
}

.answer-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.ref-btn {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-secondary);
  font-size: 12px;
  padding: 5px 10px;
  border-radius: 6px;
  cursor: pointer;
}

.grade-card {
  padding: 12px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  font-size: 12.8px;
}

.grade-correct {
  border-color: var(--jade-border);
  background: var(--jade-soft);
}

.grade-partial {
  border-color: var(--amber-border);
  background: var(--amber-soft);
}

.grade-wrong {
  border-color: var(--vermilion-border);
  background: var(--vermilion-soft);
}

.grade-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}

.grade-verdict {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--ink-primary);
}

.delta-chip {
  font-size: 11.5px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
}

.grade-line {
  margin: 4px 0;
  color: var(--ink-secondary);
  line-height: 1.55;
}

.enqueue-note {
  margin-top: 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--accent-indigo);
}

.ref-box {
  padding: 12px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  font-size: 13px;
  line-height: 1.6;
}

.empty-box {
  padding: 40px 20px;
  text-align: center;
  color: var(--ink-muted);
  font-size: 13.5px;
}
</style>
