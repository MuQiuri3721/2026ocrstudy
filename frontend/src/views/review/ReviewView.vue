<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import { BookOpen, CheckCircle2, Eye, RotateCcw, Sparkles } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { ReviewItem } from '@/types/domain'
import { useSubjectStore } from '@/stores/subject'
import MathText from '@/components/MathText.vue'
import CitationDrawer from '@/components/CitationDrawer.vue'
import InteractiveGradientCard from '@/components/motion/InteractiveGradientCard.vue'
import CardSwapDeck from '@/components/motion/CardSwapDeck.vue'
import TactilePushButton from '@/components/motion/TactilePushButton.vue'
import TransferGlowOverlay from '@/components/motion/TransferGlowOverlay.vue'

const router = useRouter()
const subjectStore = useSubjectStore()
const loading = ref(true)
const queue = ref<ReviewItem[]>([])
const completedCount = ref(0)
const showAnswer = ref(false)
const ratingBusy = ref(false)
const lastResultMsg = ref('')
const streak = ref(0)
const ratedCount = ref(0)
const clearGlowOpen = ref(false)
const swappingCard = ref(false)

const nextItemTitle = computed(() => queue.value[1]?.kpName || '')

function skipCardToBottom() {
  if (queue.value.length <= 1) return
  swappingCard.value = true
  const [first, ...rest] = queue.value
  queue.value = [...rest, first]
  showAnswer.value = false
  window.setTimeout(() => { swappingCard.value = false }, 280)
}

const citationOpen = ref(false)
const activeChunk = ref<string | null>(null)

const currentItem = computed(() => queue.value[0] || null)
const totalToday = computed(() => queue.value.length + completedCount.value)
const progressPct = computed(() =>
  totalToday.value === 0 ? 100 : Math.round((completedCount.value / totalToday.value) * 100)
)

const ratingChoices: Array<{ score: 1 | 2 | 3 | 4; label: string; hint: string; cls: string; tone: 'coral' | 'ochre' | 'blue' | 'teal' }> = [
  { score: 1, label: '1 · 忘记 (Again)', hint: '10 分钟后重现', cls: 'rate-again', tone: 'coral' },
  { score: 2, label: '2 · 困难 (Hard)', hint: '较短间隔巩固', cls: 'rate-hard', tone: 'ochre' },
  { score: 3, label: '3 · 良好 (Good)', hint: '标准记忆曲线', cls: 'rate-good', tone: 'blue' },
  { score: 4, label: '4 · 简单 (Easy)', hint: '拉长复习周期', cls: 'rate-easy', tone: 'teal' }
]

async function loadQueue() {
  loading.value = true
  try {
    queue.value = await api.getTodayReviews(subjectStore.activeSubject)
    showAnswer.value = false
  } finally {
    loading.value = false
  }
}

async function submitRating(score: 1 | 2 | 3 | 4) {
  if (!currentItem.value) return
  ratingBusy.value = true
  try {
    const res = await api.rateReview(currentItem.value.id, score)
    if (score !== 1) {
      completedCount.value += 1
      streak.value += 1
      ratedCount.value += 1
    } else {
      streak.value = 0
      ratedCount.value += 1
    }
    lastResultMsg.value =
      score === 1
        ? `已将「${currentItem.value.qid}」移回本轮队尾再练（Stability → ${res.newStability}）`
        : `FSRS 已更新：稳定性 S = ${res.newStability}，下次复习安排在 ${res.nextIntervalDays} 天后（${res.nextDueAt}）`
    toast.success(lastResultMsg.value)
    queue.value = await api.getTodayReviews(subjectStore.activeSubject)
    if (queue.value.length === 0) {
      clearGlowOpen.value = true
    }
    showAnswer.value = false
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '提交自评失败')
  } finally {
    ratingBusy.value = false
  }
}

function openChunk(code: string) {
  activeChunk.value = code
  citationOpen.value = true
}

/** 键盘优先：空格翻面，1–4 直接评分，清 20 题不用来回找鼠标 */
function handleKeyNav(e: KeyboardEvent) {
  const el = e.target as HTMLElement | null
  const tag = el?.tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA' || el?.isContentEditable) return
  if (e.metaKey || e.ctrlKey || e.altKey) return
  if (!currentItem.value) return

  if (e.code === 'Space' || e.key === 'Enter') {
    if (!showAnswer.value) {
      e.preventDefault()
      showAnswer.value = true
    }
    return
  }

  if (showAnswer.value && ['1', '2', '3', '4'].includes(e.key)) {
    e.preventDefault()
    if (ratingBusy.value) return
    void submitRating(Number(e.key) as 1 | 2 | 3 | 4)
  }
}

onMounted(() => {
  loadQueue()
  window.addEventListener('keydown', handleKeyNav)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeyNav)
})
</script>

<template>
  <div class="page-container" v-loading="loading">
    <header class="page-header">
      <div>
        <div class="page-header__eyebrow">FSRS 间隔复习 · 记忆循环</div>
        <h1 class="page-header__title">FSRS 今日错题复习</h1>
        <p class="page-header__subtitle">
          试卷错题自动入队，按 4 档记忆提取难度实时更新稳定性（Stability）与难度（Difficulty），形成长期抗遗忘闭环。
        </p>
      </div>
      <div class="head-right">
        <div class="progress-badge num-tabular">
          <span>今日进度 {{ completedCount }} / {{ totalToday }}</span>
          <el-progress :percentage="progressPct" :show-text="false" style="width: 140px" />
        </div>
        <div class="kbd-hint">
          <kbd>空格</kbd>翻面 · <kbd>1</kbd>–<kbd>4</kbd>评分
          <span v-if="streak >= 2" class="streak-pill num-tabular">连击 {{ streak }}</span>
        </div>
      </div>
    </header>

    <div v-if="lastResultMsg" class="schedule-toast num-tabular">
      <Sparkles :size="15" />
      <span>{{ lastResultMsg }}</span>
    </div>

    <!-- 复习卡片主体（E1: CardSwapDeck 叠放牌堆切换） -->
    <div v-if="currentItem" class="review-stage">
      <CardSwapDeck
        :card-key="currentItem.id"
        :remaining="queue.length"
        :next-title="nextItemTitle"
        :swapping="swappingCard"
        @skip="skipCardToBottom"
      >
        <InteractiveGradientCard>
          <article class="flashcard">
        <div class="card-meta">
          <div class="meta-left">
            <span v-if="currentItem.subjectName" class="pill-badge pill-badge--jade">{{ currentItem.subjectName }}</span>
            <span class="pill-badge pill-badge--indigo">{{ currentItem.kpName }}</span>
            <span class="pill-badge pill-badge--vermilion">{{ currentItem.errorType }}</span>
            <span class="pill-badge pill-badge--muted">{{ currentItem.state }}</span>
          </div>
          <div class="meta-right num-tabular">
            稳定性 S = {{ currentItem.stability }} · 难度 D = {{ currentItem.difficulty }} · 已练 {{ currentItem.reps }} 次
          </div>
        </div>

        <div class="card-source">
          出处：{{ currentItem.taskTitle }} · {{ currentItem.qid }}
        </div>

        <div class="card-stem">
          <MathText :content="currentItem.stem" block />
        </div>

        <div v-if="!showAnswer" class="reveal-zone">
          <el-button type="primary" size="large" @click="showAnswer = true">
            <Eye :size="16" style="margin-right: 6px" />回忆完成 · 核对原错因与规范解析
          </el-button>
        </div>

        <div v-else class="solution-zone">
          <div class="mistake-box">
            <div class="zone-label">当时的失分点回顾</div>
            <MathText :content="currentItem.studentAnswer" block />
          </div>

          <div class="correct-box">
            <div class="zone-label zone-label--jade">规范解法与关键防错</div>
            <MathText :content="currentItem.correctSolution" block />
            <div v-if="currentItem.citations.length" class="cite-row">
              <button
                v-for="code in currentItem.citations"
                :key="code"
                type="button"
                class="cite-btn"
                @click="openChunk(code)"
              >
                <BookOpen :size="12" />[{{ code }}] 查看课标原文
              </button>
            </div>
          </div>

          <div class="rating-section">
            <div class="rating-prompt">请诚实评估本次回忆的提取流畅度（FSRS 将据此重排下次复习日期）：</div>
            <div class="rating-grid">
              <TactilePushButton
                v-for="opt in ratingChoices"
                :key="opt.score"
                :tone="opt.tone"
                :disabled="ratingBusy"
                @click="submitRating(opt.score)"
              >
                <span class="rate-title">{{ opt.label }}</span>
                <span class="rate-hint">{{ opt.hint }}</span>
              </TactilePushButton>
            </div>
          </div>
        </div>
          </article>
        </InteractiveGradientCard>
      </CardSwapDeck>
    </div>

    <!-- 全部复习完成空态 -->
    <div v-else class="paper-card done-state">
      <CheckCircle2 :size="44" class="done-icon" />
      <h2 class="editorial-title">今日待复习错题已全部巩固完毕</h2>
      <p>所有错题均已按 FSRS 记忆曲线排入下一周期。你可以上传新试卷或回到学情看板复盘掌握度趋势。</p>
      <div class="done-actions">
        <el-button @click="router.push('/dashboard')">返回学情看板</el-button>
        <el-button type="primary" @click="router.push('/upload')">上传新试卷</el-button>
      </div>
    </div>

    <CitationDrawer v-model="citationOpen" :chunk-code="activeChunk" />
    <TransferGlowOverlay
      :visible="clearGlowOpen"
      step-one-text="正在写入今日 FSRS 记忆稳定性快照…"
      step-two-text="今日待复习错题已全部清空"
      detail="记忆曲线已按间隔模型自动排期，保持当前节奏！"
      @done="clearGlowOpen = false"
    />
  </div>
</template>

<style scoped>
.head-right {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 8px;
}

.progress-badge {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-secondary);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  padding: 8px 14px;
  border-radius: 10px;
}

.kbd-hint {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.kbd-hint kbd {
  font-family: var(--font-mono);
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 4px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
  color: var(--ink-muted);
}

.streak-pill {
  margin-left: 4px;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--ink-primary);
  color: var(--ink-inverse);
  font-size: 10.5px;
}

.schedule-toast {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  margin-bottom: 18px;
  border-radius: 10px;
  background: var(--brand-indigo-soft);
  border: 1px solid #C6D6E8;
  color: var(--brand-indigo);
  font-size: 13px;
  font-weight: 600;
}

.review-stage {
  max-width: 880px;
  margin: 0 auto;
}

.flashcard {
  padding: 28px 32px 32px;
}

.card-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.meta-left {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.meta-right {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-muted);
}

.card-source {
  margin-top: 12px;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.card-stem {
  margin-top: 16px;
  padding: 22px 24px;
  border-radius: var(--radius-md);
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-hairline);
  font-size: 16px;
}

.reveal-zone {
  margin-top: 28px;
  display: flex;
  justify-content: center;
}

.solution-zone {
  margin-top: 22px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.mistake-box {
  padding: 14px 18px;
  border-radius: var(--radius-md);
  background: var(--vermilion-soft);
  border: 1px solid var(--vermilion-border);
  font-size: 14px;
}

.correct-box {
  padding: 16px 18px;
  border-radius: var(--radius-md);
  background: var(--jade-soft);
  border: 1px solid var(--jade-border);
  font-size: 14.5px;
}

.zone-label {
  font-size: 12px;
  font-weight: 700;
  color: var(--vermilion);
  margin-bottom: 6px;
}

.zone-label--jade {
  color: var(--jade);
}

.cite-row {
  margin-top: 12px;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.cite-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--jade-border);
  background: var(--bg-surface);
  color: var(--jade);
  font-family: var(--font-mono);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}

.rating-section {
  margin-top: 10px;
  padding-top: 18px;
  border-top: 1px solid var(--border-hairline);
}

.rating-prompt {
  font-size: 13px;
  color: var(--ink-muted);
  margin-bottom: 12px;
}

.rating-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.rate-btn {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  cursor: pointer;
  transition: all 0.16s ease;
}

.rate-title {
  font-size: 13.5px;
  font-weight: 700;
}

.rate-hint {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.rate-again:hover { border-color: var(--vermilion); background: var(--vermilion-soft); color: var(--vermilion); }
.rate-hard:hover { border-color: var(--amber); background: var(--amber-soft); color: var(--amber); }
.rate-good:hover { border-color: var(--brand-indigo); background: var(--brand-indigo-soft); color: var(--brand-indigo); }
.rate-easy:hover { border-color: var(--jade); background: var(--jade-soft); color: var(--jade); }

.done-state {
  max-width: 600px;
  margin: 40px auto;
  padding: 48px 32px;
  text-align: center;
}

.done-icon {
  color: var(--jade);
  margin-bottom: 12px;
}

.done-state p {
  color: var(--ink-muted);
  margin: 10px 0 24px;
}

.done-actions {
  display: flex;
  justify-content: center;
  gap: 12px;
}

@media (max-width: 760px) {
  .rating-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
