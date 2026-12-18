<script setup lang="ts">
import { computed, defineAsyncComponent, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useSwipe } from '@vueuse/core'
import { toast } from 'vue-sonner'
import { releaseViewport, useViewport } from '@/composables/useViewport'
import { formatReviewState } from '@/utils/displayLabels'
import { triggerHaptic } from '@/utils/deviceCapabilities'
import {
  Activity,
  BookOpen,
  CheckCircle2,
  Eye,
  FileSpreadsheet,
  ListChecks,
  MessageSquare,
  PlayCircle,
  Sparkles
} from 'lucide-vue-next'
import { api } from '@/api/client'
import LoadErrorState from '@/components/LoadErrorState.vue'
import { useLoadError } from '@/composables/useLoadError'
import type { ReviewItem } from '@/types/domain'
import { useSubjectStore } from '@/stores/subject'
import MathText from '@/components/MathText.vue'
import CitationDrawer from '@/components/CitationDrawer.vue'
import InteractiveGradientCard from '@/components/motion/InteractiveGradientCard.vue'
import CardSwapDeck from '@/components/motion/CardSwapDeck.vue'
import TactilePushButton from '@/components/motion/TactilePushButton.vue'
import TransferGlowOverlay from '@/components/motion/TransferGlowOverlay.vue'
import NotesHighlighter from '@/components/motion/NotesHighlighter.vue'
import FsrsRetentionChart from '@/components/motion/FsrsRetentionChart.vue'

const AdaptiveQuizDrawer = defineAsyncComponent(() => import('@/components/AdaptiveQuizDrawer.vue'))
const PracticeSheetDrawer = defineAsyncComponent(() => import('@/components/PracticeSheetDrawer.vue'))

const router = useRouter()
const subjectStore = useSubjectStore()
const { isMobile } = useViewport()
const reviewCardEl = ref<HTMLElement | null>(null)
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

const citationOpen = ref(false)
const activeChunk = ref<string | null>(null)
const quizOpen = ref(false)
const sheetOpen = ref(false)

const currentItem = computed(() => queue.value[0] || null)
const nextItemTitle = computed(() => queue.value[1]?.kpName || '')
const totalToday = computed(() => queue.value.length + completedCount.value)
const progressPct = computed(() =>
  totalToday.value === 0 ? 100 : Math.round((completedCount.value / totalToday.value) * 100)
)

/** FSRS 幂律记忆保留曲线：R(t) = (1 + t / (9 * S))^-1 */
function calcRetention(stability: number, day: number): number {
  const s = Math.max(0.5, stability)
  return Math.pow(1 + day / (9 * s), -1)
}

const boostedStability = computed(() => Number(((currentItem.value?.stability ?? 1.2) * 2.35).toFixed(1)))
const day14BasePct = computed(() => Math.round(calcRetention(currentItem.value?.stability ?? 1.2, 14) * 100))
const day14BoostPct = computed(() => Math.round(calcRetention(boostedStability.value, 14) * 100))
const day14GainPct = computed(() => Math.max(1, day14BoostPct.value - day14BasePct.value))
const stabilityBarPct = computed(() => Math.min(100, Math.round(((currentItem.value?.stability ?? 1) / 14) * 100)))
const difficultyBarPct = computed(() => Math.min(100, Math.round(((currentItem.value?.difficulty ?? 5) / 10) * 100)))

const ratingChoices: Array<{
  score: 1 | 2 | 3 | 4
  label: string
  hint: string
  tone: 'coral' | 'ochre' | 'blue' | 'teal'
}> = [
  { score: 1, label: '1 · 忘记', hint: '移回本轮队尾再练', tone: 'coral' },
  { score: 2, label: '2 · 困难', hint: '较短间隔巩固', tone: 'ochre' },
  { score: 3, label: '3 · 良好', hint: '标准记忆曲线', tone: 'blue' },
  { score: 4, label: '4 · 简单', hint: '拉长复习周期', tone: 'teal' }
]

function skipCardToBottom() {
  if (queue.value.length <= 1) return
  swappingCard.value = true
  const [first, ...rest] = queue.value
  queue.value = [...rest, first]
  showAnswer.value = false
  window.setTimeout(() => {
    swappingCard.value = false
  }, 280)
}

function jumpToCard(id: number) {
  const idx = queue.value.findIndex((item) => item.id === id)
  if (idx <= 0) return
  const target = queue.value[idx]
  const others = queue.value.filter((_, i) => i !== idx)
  queue.value = [target, ...others]
  showAnswer.value = false
}

let queueRequest: Promise<void> | null = null

/* 队列拉不到时牌堆是空的 —— 那是「服务挂了」，不是「今天没到复习时间」 */
const { error: loadError, capture: captureLoadError, clear: clearLoadError } = useLoadError('加载今日复习队列失败')

function loadQueue(): Promise<void> {
  if (queueRequest) return queueRequest
  queueRequest = (async () => {
    loading.value = true
    clearLoadError()
    try {
      queue.value = await api.getTodayReviews(subjectStore.activeSubject)
      showAnswer.value = false
    } catch (err) {
      captureLoadError(err, '加载今日复习队列失败')
      toast.error(err instanceof Error ? err.message : '加载今日复习队列失败')
    } finally {
      loading.value = false
    }
  })().finally(() => {
    queueRequest = null
  })
  return queueRequest
}

watch(
  () => subjectStore.activeSubject,
  () => {
    completedCount.value = 0
    ratedCount.value = 0
    streak.value = 0
    lastResultMsg.value = ''
    showAnswer.value = false
    queue.value = []
    void loadQueue()
  }
)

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

/** 键盘优先：空格翻面，1–4 直接评分 */
function handleKeyNav(e: KeyboardEvent) {
  const el = e.target as HTMLElement | null
  const tag = el?.tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA' || el?.isContentEditable) return
  if (e.metaKey || e.ctrlKey || e.altKey || quizOpen.value || sheetOpen.value) return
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
  void loadQueue()
  window.addEventListener('keydown', handleKeyNav)
})

onActivated(() => {
  window.addEventListener('keydown', handleKeyNav)
  void loadQueue()
})

onDeactivated(() => {
  window.removeEventListener('keydown', handleKeyNav)
})

onBeforeUnmount(() => {
  releaseViewport()
  window.removeEventListener('keydown', handleKeyNav)
})

useSwipe(reviewCardEl, {
  threshold: 64,
  onSwipeEnd(_e, dir) {
    if (!isMobile.value || !showAnswer.value || ratingBusy.value || !currentItem.value) return
    if (dir === 'left') {
      triggerHaptic('warning')
      void submitRating(1)
    } else if (dir === 'right') {
      triggerHaptic('success')
      void submitRating(3)
    }
  }
})
</script>

<template>
  <div class="page-container is-fill" v-loading="loading">
    <LoadErrorState
      v-if="!loading && loadError"
      style="margin-bottom: 14px"
      :message="loadError"
      title="今日复习队列没能加载出来"
      @retry="loadQueue()"
    />
    <header v-if="!isMobile" class="page-header">
      <div>
        <div class="page-header__eyebrow">错题记忆闭环 · 靶向特训中心</div>
        <h1 class="page-header__title">FSRS 复习与靶向特训中心</h1>
        <p class="page-header__subtitle">
          集错题闪卡牌堆、实时记忆衰减曲线、同考点自适应微测验与 A4 错题组卷于一体，打通从「改错」到「长期记住」的完整闭环。
        </p>
      </div>
      <div class="head-right">
        <div class="head-actions">
          <el-button size="small" @click="sheetOpen = true">
            <FileSpreadsheet :size="13" style="margin-right: 5px" />导出错题复习卷
          </el-button>
          <el-button size="small" type="primary" @click="quizOpen = true">
            <PlayCircle :size="13" style="margin-right: 5px" />自适应靶向微测
          </el-button>
        </div>
        <div class="head-telemetry">
          <div class="progress-badge num-tabular">
            <span>今日进度 {{ completedCount }} / {{ totalToday }}</span>
            <el-progress :percentage="progressPct" :show-text="false" style="width: 110px" />
          </div>
          <div class="kbd-hint">
            <kbd>空格</kbd>翻面 · <kbd>1</kbd>–<kbd>4</kbd>评分
            <span v-if="streak >= 2" class="streak-pill num-tabular">连击 {{ streak }}</span>
          </div>
        </div>
      </div>
    </header>

    <div v-else class="m-review-bar">
      <div class="m-review-bar__left num-tabular">
        <span>进度 {{ completedCount }}/{{ totalToday }}</span>
        <el-progress :percentage="progressPct" :show-text="false" style="width: 68px" />
        <span v-if="streak >= 2" class="streak-pill">连击 {{ streak }}</span>
      </div>
      <div class="m-review-bar__actions">
        <el-button size="small" @click="sheetOpen = true">组卷</el-button>
        <el-button size="small" type="primary" @click="quizOpen = true">微测</el-button>
      </div>
    </div>

    <div v-if="lastResultMsg" class="schedule-toast num-tabular">
      <Sparkles :size="15" />
      <span>{{ lastResultMsg }}</span>
    </div>

    <!-- 全宽 7:4 等高双栏研学工作台 -->
    <div v-if="currentItem" class="review-workspace">
      <!-- 左侧 7 列：错题闪卡牌堆主战区 + 下方 FSRS 曲线与靶向强化双卡 -->
      <section class="review-main">
        <CardSwapDeck
          :card-key="currentItem.id"
          :remaining="queue.length"
          :next-title="nextItemTitle"
          :swapping="swappingCard"
          @skip="skipCardToBottom"
        >
          <InteractiveGradientCard>
            <article ref="reviewCardEl" class="flashcard">
              <div class="card-meta">
                <div class="meta-left">
                  <span v-if="currentItem.subjectName" class="pill-badge pill-badge--jade">{{ currentItem.subjectName }}</span>
                  <span class="pill-badge pill-badge--indigo">{{ currentItem.kpName }}</span>
                  <span class="pill-badge pill-badge--vermilion">{{ currentItem.errorType }}</span>
                  <span class="pill-badge pill-badge--muted">{{ formatReviewState(currentItem.state) }}</span>
                </div>
                <div class="meta-right num-tabular">
                  S = {{ currentItem.stability }} · D = {{ currentItem.difficulty }} · 已练 {{ currentItem.reps }} 次
                </div>
              </div>

              <div class="card-source">
                出处：{{ currentItem.taskTitle }} · {{ currentItem.qid }}
              </div>

              <div class="card-stem">
                <MathText :content="currentItem.stem" block />
              </div>

              <div v-if="!showAnswer" class="reveal-zone">
                <el-button type="primary" size="large" @click="triggerHaptic('light'); showAnswer = true">
                  <Eye :size="16" style="margin-right: 6px" />回忆完成 · 核对原错因与规范解析
                </el-button>
                <p v-if="isMobile" class="m-swipe-tip">
                  翻面后可左滑「忘记」，右滑「良好」并触发触觉反馈
                </p>
              </div>

              <div v-else class="solution-zone">
                <NotesHighlighter :key="currentItem.id">
                  <div class="mistake-box">
                    <div class="zone-label">当时的失分点回顾</div>
                    <MathText :content="currentItem.studentAnswer" block />
                  </div>

                  <div class="correct-box">
                    <div class="zone-label zone-label--jade">规范解法与关键防错（划选文字可荧光标色）</div>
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
                </NotesHighlighter>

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

        <!-- 左栏底部等高双卡：FSRS 交互记忆曲线 + 联动靶向强化 -->
        <div class="main-sub-grid">
          <InteractiveGradientCard class="sub-card-shell">
            <section class="rail-card rail-card--stretch">
              <div class="rail-head">
                <h2 class="rail-title"><Activity :size="14" class="ico-teal" />FSRS 14日记忆保留预测</h2>
                <span class="rail-meta num-tabular">S: {{ currentItem.stability }} → {{ boostedStability }} 天</span>
              </div>
              <FsrsRetentionChart
                :stability="currentItem.stability"
                :boosted-stability="boostedStability"
                :card-key="currentItem.id"
              />
              <div class="rail-metrics num-tabular">
                <div class="rm-cell">
                  <div class="rm-top">
                    <span>稳定性 S</span>
                    <strong>{{ currentItem.stability }} 天</strong>
                  </div>
                  <div class="rm-bar"><i class="rm-fill rm-fill--blue" :style="{ width: `${stabilityBarPct}%` }" /></div>
                </div>
                <div class="rm-cell">
                  <div class="rm-top">
                    <span>难度 D</span>
                    <strong>{{ currentItem.difficulty }} / 10</strong>
                  </div>
                  <div class="rm-bar"><i class="rm-fill rm-fill--amber" :style="{ width: `${difficultyBarPct}%` }" /></div>
                </div>
                <div class="rm-cell">
                  <div class="rm-top">
                    <span>本轮连击</span>
                    <strong class="c-teal">{{ streak }} 题</strong>
                  </div>
                  <div class="rm-bar"><i class="rm-fill rm-fill--teal" :style="{ width: `${Math.min(100, streak * 20 || 12)}%` }" /></div>
                </div>
              </div>
            </section>
          </InteractiveGradientCard>

          <InteractiveGradientCard class="sub-card-shell">
            <section class="rail-card rail-card--stretch rail-card--actions">
              <div class="rail-head">
                <h2 class="rail-title"><Sparkles :size="14" class="ico-blue" />联动靶向强化</h2>
                <span class="rail-meta num-tabular">+{{ day14GainPct }}% 留存</span>
              </div>
              <div class="target-focus-box">
                <div class="tf-row">
                  <span class="tf-label">当前靶点</span>
                  <strong class="tf-val">{{ currentItem.kpName }}</strong>
                </div>
                <div class="tf-row">
                  <span class="tf-label">归因标签</span>
                  <span class="tf-tag">{{ currentItem.errorType }} · 预计 3 分钟</span>
                </div>
              </div>
              <p class="rail-tip">
                针对本考点一键发起 3 题自适应变式微测，或导出 A4 错题巩固卷离线刷题。
              </p>
              <div class="rail-btns">
                <button type="button" class="rail-action-btn is-primary" @click="quizOpen = true">
                  <PlayCircle :size="14" />发起同考点微测
                </button>
                <button type="button" class="rail-action-btn" @click="sheetOpen = true">
                  <FileSpreadsheet :size="14" />生成 A4 复习卷
                </button>
                <button type="button" class="rail-action-btn rail-action-btn--ghost" @click="router.push('/chat')">
                  <MessageSquare :size="13" />去 AI 导师追问此考点
                </button>
              </div>
            </section>
          </InteractiveGradientCard>
        </div>
      </section>

      <!-- 右侧 4 列：通高今日待复习队列（与左栏完全等高对齐） -->
      <aside class="review-rail">
        <section class="rail-card queue-card">
          <div class="rail-head">
            <h2 class="rail-title"><ListChecks :size="14" class="ico-blue" />今日待复习队列</h2>
            <span class="rail-count num-tabular">{{ queue.length }} 题待清</span>
          </div>
          <div class="queue-list">
            <button
              v-for="(item, idx) in queue"
              :key="item.id"
              type="button"
              class="queue-row"
              :class="{ 'is-active': idx === 0 }"
              @click="jumpToCard(item.id)"
            >
              <span class="queue-idx num-tabular">{{ String(idx + 1).padStart(2, '0') }}</span>
              <div class="queue-info">
                <strong>{{ item.kpName }}</strong>
                <span>{{ item.errorType }} · {{ item.qid }}</span>
              </div>
              <span class="queue-stab num-tabular">S={{ item.stability }}</span>
            </button>
          </div>
          <div class="queue-foot num-tabular">
            <span>已评 {{ ratedCount }} 题</span>
            <span>·</span>
            <span>完成 {{ completedCount }} / {{ totalToday }}</span>
            <span>·</span>
            <span>点击任意题立即跳转</span>
          </div>
        </section>
      </aside>
    </div>

    <!-- 全部复习完成空态 -->
    <div v-else class="paper-card done-state">
      <CheckCircle2 :size="44" class="done-icon" />
      <h2 class="editorial-title">今日待复习错题已全部巩固完毕</h2>
      <p>所有错题均已按 FSRS 记忆曲线排入下一周期。你可以发起一轮靶向变式微测，或导出 A4 错题卷巩固。</p>
      <div class="done-actions">
        <el-button @click="sheetOpen = true">导出错题复习卷</el-button>
        <el-button type="primary" @click="quizOpen = true">发起自适应微测</el-button>
        <el-button @click="router.push('/dashboard')">返回学情看板</el-button>
      </div>
    </div>

    <CitationDrawer v-model="citationOpen" :chunk-code="activeChunk" />
    <AdaptiveQuizDrawer v-model="quizOpen" :subject="subjectStore.activeSubject" />
    <PracticeSheetDrawer v-model="sheetOpen" :subject="subjectStore.activeSubject" />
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
  flex-shrink: 0;
}

.page-header > div:first-child {
  flex: 1;
  min-width: 280px;
}

.head-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.head-telemetry {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.progress-badge {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  padding: 6px 12px;
  border-radius: 9px;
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
  font-size: 11px;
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
  background: rgba(61, 165, 153, 0.22);
  color: #6ce0cc;
  font-size: 11.5px;
}

.schedule-toast {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  margin-bottom: 16px;
  border-radius: 10px;
  background: rgba(75, 163, 227, 0.12);
  border: 1px solid rgba(75, 163, 227, 0.35);
  color: #8ccbf5;
  font-size: 13px;
  font-weight: 600;
}

/* 全宽 7:4 等高双栏工作台 */
.review-workspace {
  display: grid;
  grid-template-columns: minmax(0, 7fr) minmax(300px, 4fr);
  gap: 18px;
  align-items: stretch;
  /* 配合 .page-container.is-fill：工作台吃掉剩余高度，右栏队列与左栏同高并铺到页面底部 */
  flex: 1 1 auto;
  min-height: 0;
  min-width: 0;
  max-width: 100%;
}

.review-main {
  min-width: 0;
  max-width: 100%;
  display: flex;
  flex-direction: column;
  gap: 34px;
}

/* 牌堆吃掉剩余高度：卡片本体长到填满，而不是让背后的幽灵卡撑出一个空心大框 */
.review-main > :first-child {
  flex: 1 1 auto;
  min-height: 0;
}

.review-main :deep(.swap-deck) {
  display: flex;
  flex-direction: column;
  height: 100%;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  box-sizing: border-box;
}

.review-main :deep(.deck-front) {
  display: flex;
  flex: 1 1 auto;
  min-height: 0;
  min-width: 0;
  max-width: 100%;
}

.review-main :deep(.ig-card),
.review-main :deep(.ig-content) {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-height: 0;
  min-width: 0;
  max-width: 100%;
}

.review-main .flashcard {
  flex: 1 1 auto;
  min-width: 0;
  max-width: 100%;
  box-sizing: border-box;
}

.main-sub-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(0, 0.95fr);
  gap: 14px;
  align-items: stretch;
  min-width: 0;
  max-width: 100%;
}

.curve-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.curve-side {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.flashcard {
  padding: 24px 26px 26px;
}

.card-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.meta-left {
  display: flex;
  gap: 7px;
  flex-wrap: wrap;
}

.meta-right {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
}

.card-source {
  margin-top: 10px;
  font-size: 12px;
  color: var(--ink-muted);
}

.card-stem {
  margin-top: 14px;
  padding: 20px 22px;
  border-radius: var(--radius-md);
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-hairline);
  font-size: 15.5px;
  min-width: 0;
  max-width: 100%;
  overflow-x: auto;
  box-sizing: border-box;
}

.card-stem :deep(.katex-display) {
  max-width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
}

.reveal-zone {
  margin-top: 24px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.m-review-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 12px;
  margin-bottom: 10px;
  border-radius: 12px;
  border: 1px solid rgba(56, 189, 248, 0.2);
  background: rgba(15, 25, 38, 0.9);
}

.m-review-bar__left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.m-review-bar__actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.solution-zone {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.mistake-box {
  padding: 13px 16px;
  border-radius: var(--radius-md);
  background: var(--vermilion-soft);
  border: 1px solid var(--vermilion-border);
  font-size: 13.5px;
  margin-bottom: 12px;
}

.correct-box {
  padding: 15px 16px;
  border-radius: var(--radius-md);
  background: var(--jade-soft);
  border: 1px solid var(--jade-border);
  font-size: 14px;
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
  margin-top: 10px;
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
  margin-top: 6px;
  padding-top: 16px;
  border-top: 1px solid var(--border-hairline);
}

.rating-prompt {
  font-size: 12.5px;
  color: var(--ink-muted);
  margin-bottom: 10px;
}

.rating-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.rate-title {
  font-size: 13px;
  font-weight: 700;
}

.rate-hint {
  font-size: 11px;
  color: var(--ink-muted);
}

/* 右侧 4 列通高队列侧栏 */
.review-rail {
  display: flex;
  flex-direction: column;
  padding-top: 28px;
  min-width: 0;
  max-width: 100%;
}

.queue-card {
  flex: 1;
  justify-content: flex-start;
}

.queue-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
  flex: 1;
  overflow-y: auto;
  max-height: 520px;
}

.queue-foot {
  margin-top: auto;
  padding-top: 10px;
  border-top: 1px solid rgba(56, 86, 118, 0.3);
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: var(--ink-subtle);
  flex-wrap: wrap;
}

.rail-card {
  padding: 15px 16px;
  border-radius: 14px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.rail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.rail-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink-primary);
}

.ico-blue { color: #4ba3e3; }
.ico-teal { color: #3da599; }

.rail-count,
.rail-meta {
  font-size: 11px;
  color: var(--ink-muted);
  padding: 2px 8px;
  border-radius: 99px;
  background: rgba(15, 24, 36, 0.72);
  border: 1px solid rgba(56, 86, 118, 0.35);
}

.queue-row {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 8px 10px;
  border-radius: 9px;
  border: 1px solid rgba(56, 86, 118, 0.3);
  background: rgba(14, 23, 35, 0.65);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease;
}

.queue-row:hover {
  border-color: rgba(75, 163, 227, 0.55);
  background: rgba(24, 40, 60, 0.8);
}

.queue-row.is-active {
  border-color: rgba(75, 163, 227, 0.7);
  background: rgba(30, 54, 82, 0.85);
}

.queue-idx {
  font-size: 11px;
  font-weight: 700;
  color: #6bb9ee;
  width: 20px;
  flex-shrink: 0;
}

.queue-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.queue-info strong {
  font-size: 12px;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.queue-info span {
  font-size: 11px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.queue-stab {
  font-size: 11px;
  color: #79d8c9;
  flex-shrink: 0;
}

.fsrs-svg {
  width: 100%;
  height: auto;
  display: block;
  border-radius: 10px;
  background: rgba(13, 22, 34, 0.82);
  border: 1px solid rgba(56, 86, 118, 0.34);
  padding: 8px 10px 6px;
}

.target-focus-box {
  padding: 10px 12px;
  border-radius: 9px;
  background: rgba(13, 22, 34, 0.78);
  border: 1px solid rgba(56, 86, 118, 0.32);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.tf-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.tf-label {
  font-size: 11px;
  color: var(--ink-subtle);
  flex-shrink: 0;
}

.tf-val {
  font-size: 12.5px;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tf-tag {
  font-size: 11.5px;
  color: #79d8c9;
  font-weight: 600;
}

.rail-action-btn--ghost {
  background: transparent;
  border-style: dashed;
  border-color: rgba(75, 163, 227, 0.32);
  color: var(--ink-muted);
  font-size: 12px;
}

.rail-action-btn--ghost:hover {
  border-color: rgba(75, 163, 227, 0.65);
  color: #dff2ff;
}

.curve-legend {
  display: flex;
  align-items: center;
  gap: 14px;
  font-size: 11px;
  color: var(--ink-muted);
}

.curve-legend span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.dot-coral,
.dot-blue {
  width: 8px;
  height: 3px;
  border-radius: 2px;
  display: inline-block;
}
.dot-coral { background: #d96b76; }
.dot-blue { background: #4ba3e3; }

.rail-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.sub-card-shell {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.rail-card--stretch {
  height: 100%;
  background: transparent;
  border: none;
  padding: 16px 18px;
  gap: 12px;
}

.rm-cell {
  padding: 9px 11px;
  border-radius: 9px;
  background: rgba(11, 20, 33, 0.85);
  border: 1px solid rgba(72, 114, 156, 0.28);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.rm-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
}

.rm-cell span {
  font-size: 11px;
  color: var(--ink-subtle);
  white-space: nowrap;
}

.rm-cell strong {
  font-size: 13.5px;
  color: var(--ink-primary);
  white-space: nowrap;
}

.rm-bar {
  height: 3px;
  border-radius: 99px;
  background: rgba(56, 86, 118, 0.32);
  overflow: hidden;
}

.rm-fill {
  display: block;
  height: 100%;
  border-radius: 99px;
  transition: width 0.35s ease;
}

.rm-fill--blue { background: linear-gradient(90deg, #38bdf8, #4ba3e3); }
.rm-fill--amber { background: linear-gradient(90deg, #f59e0b, #fbbf24); }
.rm-fill--teal { background: linear-gradient(90deg, #2dd4bf, #5eead4); }

.c-teal { color: #54d6bc !important; }

.rail-tip {
  margin: 0;
  font-size: 12px;
  color: var(--ink-muted);
  line-height: 1.55;
}

.rail-btns {
  display: grid;
  grid-template-columns: 1fr;
  gap: 8px;
}

.rail-action-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 9px 12px;
  border-radius: 9px;
  border: 1px solid var(--border-hairline);
  background: rgba(15, 24, 36, 0.78);
  color: var(--ink-secondary);
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 0.16s ease, color 0.16s ease, transform 0.15s ease;
}

.rail-action-btn:hover {
  border-color: rgba(75, 163, 227, 0.65);
  color: #eef6ff;
}

.rail-action-btn.is-primary {
  background: rgba(75, 163, 227, 0.18);
  border-color: rgba(75, 163, 227, 0.52);
  color: #dff2ff;
}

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
  flex-wrap: wrap;
}

.rail-card--actions {
  justify-content: space-between;
}

@media (max-width: 1080px) {
  .review-workspace,
  .main-sub-grid,
  .curve-body {
    grid-template-columns: 1fr;
  }
  .review-rail {
    padding-top: 0;
  }
}

@media (max-width: 900px) {
  .head-right {
    width: 100%;
    max-width: 100%;
    align-items: flex-start;
    flex-shrink: 1;
  }
  .page-header > div:first-child {
    min-width: 0;
  }
}

@media (max-width: 760px) {
  .rating-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .review-main {
    gap: 16px;
  }
  .flashcard {
    padding: 16px 14px 18px;
  }
  .card-stem {
    padding: 14px;
    font-size: 14.5px;
  }
  .reveal-zone {
    margin-top: 16px;
    gap: 10px;
  }
  .reveal-zone :deep(.el-button) {
    width: 100%;
    max-width: 340px;
    height: auto !important;
    min-height: 44px;
    padding: 11px 16px;
    white-space: normal;
    line-height: 1.4;
  }
  .m-swipe-tip {
    margin: 2px 0 0;
    font-size: 11.5px;
    line-height: 1.45;
    text-align: center;
    color: var(--ink-subtle);
  }
}
</style>
