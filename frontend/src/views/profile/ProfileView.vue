<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import {
  ArrowRight,
  Brain,
  CheckCircle2,
  Compass,
  FileText,
  GitBranch,
  PlayCircle,
  Sparkles,
  Target
} from 'lucide-vue-next'
import type { EChartsType } from '@/utils/echarts'
import { CHART_INK, autoResize, initChart } from '@/utils/chart'
import { api } from '@/api/client'
import StudyHeatmapCard from '@/components/StudyHeatmapCard.vue'
import { useSubjectStore } from '@/stores/subject'
// 抽屉体积较大，首屏不参与解析，点击时再按需加载
const AdaptiveQuizDrawer = defineAsyncComponent(() => import('@/components/AdaptiveQuizDrawer.vue'))
const PracticeSheetDrawer = defineAsyncComponent(() => import('@/components/PracticeSheetDrawer.vue'))
import type { LearnerProfileOverview } from '@/types/domain'

const router = useRouter()
const subjectStore = useSubjectStore()

const loading = ref(true)
const quizOpen = ref(false)
const sheetOpen = ref(false)

const profile = ref<LearnerProfileOverview | null>(null)

const checkedDays = ref<Record<string, boolean>>({})
const streakDays = ref(0)

const radarEl = ref<HTMLDivElement | null>(null)
let radarChart: EChartsType | null = null

const completedCount = computed(() => Object.values(checkedDays.value).filter(Boolean).length)

const leverageCount = computed(() => profile.value?.leverageTargets?.length ?? 0)

async function toggleDay(dayKey: string) {
  const nextVal = !checkedDays.value[dayKey]
  checkedDays.value = { ...checkedDays.value, [dayKey]: nextVal }
  try {
    const res = await api.checkinStudyPlan(subjectStore.activeSubject, dayKey, nextVal)
    checkedDays.value = res.planCheckins || checkedDays.value
    streakDays.value = res.streakDays ?? completedCount.value
    toast.success(nextVal ? `${dayKey} 攻坚任务已打卡入库` : `已取消 ${dayKey} 打卡`)
  } catch {
    // 兼容后端旧版本降级
  }
}

function renderRadar() {
  if (!radarEl.value || !profile.value) return
  radarChart = initChart(radarEl.value, radarChart)
  const dims = profile.value.dimensions
  radarChart.setOption({
    tooltip: { trigger: 'item' },
    radar: {
      radius: '66%',
      splitNumber: 4,
      axisName: { color: CHART_INK.inkSoft, fontSize: 12 },
      splitLine: { lineStyle: { color: CHART_INK.hairline } },
      splitArea: { areaStyle: { color: ['rgba(23,24,26,0.012)', 'rgba(23,24,26,0.035)'] } },
      axisLine: { lineStyle: { color: CHART_INK.hairline } },
      indicator: dims.map((d) => ({ name: d.name, max: 100 }))
    },
    series: [
      {
        name: '五维认知评估',
        type: 'radar',
        symbol: 'circle',
        symbolSize: 5,
        lineStyle: { color: CHART_INK.vermilion, width: 1.8 },
        itemStyle: { color: CHART_INK.vermilion, borderColor: '#FFFFFF', borderWidth: 1.5 },
        areaStyle: { color: 'rgba(180,35,24,0.075)' },
        emphasis: {
          lineStyle: { width: 2.4 },
          areaStyle: { color: 'rgba(180,35,24,0.14)' }
        },
        data: [{ value: dims.map((d) => d.score), name: profile.value.archetype.title }]
      }
    ]
  })
}

async function loadAll() {
  loading.value = true
  try {
    const p = await api.getLearnerProfile(subjectStore.activeSubject)
    profile.value = p
    checkedDays.value = p.planCheckins || {}
    streakDays.value = p.streakDays ?? Object.values(checkedDays.value).filter(Boolean).length
    await nextTick()
    renderRadar()
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '加载个人认知画像失败')
  } finally {
    loading.value = false
  }
}

let stopObserve: (() => void) | null = null

function handleResize() {
  radarChart?.resize()
}

watch(() => subjectStore.activeSubject, loadAll)

onMounted(() => {
  loadAll()
  window.addEventListener('resize', handleResize)
  stopObserve = autoResize(radarEl.value, handleResize)
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  stopObserve?.()
  radarChart?.dispose()
  radarChart = null
})
</script>

<template>
  <div class="page-container" v-loading="loading">
    <header class="page-header">
      <div>
        <div class="page-header__eyebrow">
          认知画像 · {{ subjectStore.activeLabel }}
        </div>
        <h1 class="page-header__title">个人认知画像</h1>
        <p class="page-header__subtitle">
          沉淀五维认知原型、AI 导师证据评语、高杠杆靶点排行、错因基因与跨学科能力矩阵，并把诊断结论落成可打卡的 7 日攻坚处方。
        </p>
      </div>
      <div class="header-actions">
        <el-button @click="sheetOpen = true">
          <FileText :size="13" style="margin-right: 5px" />纸质复习卷 / Anki
        </el-button>
        <el-button @click="quizOpen = true">
          <PlayCircle :size="13" style="margin-right: 5px" />AI 靶向微测验
        </el-button>
        <el-button type="primary" @click="router.push('/knowledge')">
          双链知识库<ArrowRight :size="13" style="margin-left: 5px" />
        </el-button>
      </div>
    </header>

    <template v-if="profile">
      <!-- 一、认知原型 + AI 导师证据评语 + 核心指标 -->
      <section class="hero-card paper-card">
        <div class="hero-main">
          <div class="archetype-badge">
            <Brain :size="14" />
            <span>元认知学习原型</span>
            <span v-if="profile.insight?.model" class="model-tag">{{ profile.insight.model }}</span>
          </div>
          <div class="hero-title-row">
            <h2 class="archetype-title">{{ profile.archetype.title }}</h2>
            <div class="readiness">
              <svg class="readiness-ring" viewBox="0 0 44 44" aria-hidden="true">
                <circle cx="22" cy="22" r="18" class="ring-track" />
                <circle
                  cx="22"
                  cy="22"
                  r="18"
                  class="ring-fill"
                  :stroke-dasharray="`${(profile.archetype.readinessIndex / 100) * 113} 113`"
                />
              </svg>
              <div class="readiness-meta">
                <span class="readiness-num num-tabular">{{ profile.archetype.readinessIndex }}</span>
                <span class="readiness-label">学科就绪度 / 100</span>
              </div>
            </div>
          </div>
          <p class="archetype-tagline">{{ profile.archetype.tagline }}</p>
          <div class="advice-strip">
            <Compass :size="15" class="advice-strip__icon" />
            <span>{{ profile.insight?.motto || profile.archetype.advice }}</span>
          </div>

          <div v-if="profile.insight?.insights?.length" class="structured-insights">
            <div v-for="(item, idx) in profile.insight.insights" :key="idx" class="s-insight">
              <div class="s-insight__head">
                <Sparkles :size="12" class="insight-icon" />
                <strong>{{ item.title }}</strong>
                <span class="s-evidence num-tabular">{{ item.evidence }}</span>
              </div>
              <p class="s-insight__detail">{{ item.detail }}</p>
            </div>
          </div>
          <div v-else-if="profile.aiInsights?.length" class="insights-list">
            <div v-for="(tip, idx) in profile.aiInsights" :key="idx" class="insight-item">
              <Sparkles :size="12" class="insight-icon" />
              <span>{{ tip }}</span>
            </div>
          </div>
        </div>

        <div class="hero-right">
          <div class="hero-stats num-tabular">
            <div class="stat-box">
              <span class="stat-label">累计研学试卷</span>
              <strong class="stat-value">{{ profile.stats.totalTasks }} 份</strong>
              <span class="stat-sub">已结构化 {{ profile.stats.totalQuestions }} 题</span>
            </div>
            <div class="stat-box">
              <span class="stat-label">平均知识点掌握度</span>
              <strong class="stat-value">{{ Math.round(profile.stats.avgMastery * 100) }}%</strong>
              <span class="stat-sub">错题 / 半对 {{ profile.stats.wrongOrHalfCount }} 题</span>
            </div>
            <div class="stat-box">
              <span class="stat-label">FSRS 平均稳定性</span>
              <strong class="stat-value">{{ profile.stats.avgFsrsStability }} 天</strong>
              <span class="stat-sub">今日待复习 {{ profile.stats.dueReviewCount }} 题</span>
            </div>
            <div class="stat-box">
              <span class="stat-label">高杠杆提分靶点</span>
              <strong class="stat-value">{{ leverageCount }} 个</strong>
              <span class="stat-sub">周度攻坚已打卡 {{ completedCount }} / 7 天</span>
            </div>
          </div>
          <div v-if="profile.insight?.reviewRhythm" class="rhythm-card">
            <span class="rhythm-label">推荐复习节律</span>
            <p class="rhythm-text">{{ profile.insight.reviewRhythm }}</p>
          </div>
        </div>
      </section>

      <!-- 二、五维认知雷达 + 高杠杆提分靶点 & 错因基因 -->
      <section class="analytics-grid">
        <div class="paper-card panel-card">
          <div class="panel-head">
            <div>
              <h3 class="panel-title">五维认知能力雷达</h3>
              <p class="panel-desc">由批改得分、先修图拓扑与 FSRS 稳定性确定性公式算出</p>
            </div>
          </div>
          <div ref="radarEl" class="radar-canvas"></div>
          <div class="dim-legend">
            <div v-for="d in profile.dimensions" :key="d.name" class="dim-row">
              <div class="dim-row__top">
                <span class="dim-name">{{ d.name }}</span>
                <span class="dim-score num-tabular">{{ d.score }} 分</span>
              </div>
              <div class="dim-basis">{{ d.basis }}</div>
            </div>
          </div>
        </div>

        <div class="right-stack">
          <div class="paper-card panel-card">
            <div class="panel-head">
              <div>
                <h3 class="panel-title">
                  <Target :size="15" style="vertical-align: -2px; margin-right: 6px" />高杠杆提分靶点排行
                </h3>
                <p class="panel-desc">杠杆指数 = 薄弱度 × (1 + 0.35 × 解锁下游考点数)</p>
              </div>
              <div class="head-links">
                <button type="button" class="link-btn" @click="quizOpen = true">
                  <PlayCircle :size="13" />针对性出题特训
                </button>
                <button type="button" class="link-btn" @click="router.push('/task/latest')">
                  归因台 <ArrowRight :size="13" />
                </button>
              </div>
            </div>

            <div class="target-list">
              <div v-for="(t, i) in profile.leverageTargets" :key="t.kpCode" class="target-row">
                <div class="target-rank num-tabular">0{{ i + 1 }}</div>
                <div class="target-body">
                  <div class="target-head">
                    <span class="target-name">{{ t.kpName }}</span>
                    <span class="target-code num-tabular">{{ t.kpCode }}</span>
                    <span v-if="t.downstreamCount > 0" class="unlock-tag">
                      <GitBranch :size="11" />解锁 {{ t.downstreamCount }} 个下游考点
                    </span>
                  </div>
                  <div class="target-bar-row">
                    <div class="bar-track">
                      <div
                        class="bar-fill"
                        :class="{ 'bar-fill--weak': t.mastery < 0.55, 'bar-fill--mid': t.mastery >= 0.55 && t.mastery < 0.75 }"
                        :style="{ width: `${Math.round(t.mastery * 100)}%` }"
                      ></div>
                    </div>
                    <span class="target-meta num-tabular">
                      掌握 {{ Math.round(t.mastery * 100) }}% · 杠杆 {{ t.leverageScore }}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="paper-card panel-card">
            <div class="panel-head">
              <div>
                <h3 class="panel-title">错因基因分布（Error DNA）</h3>
                <p class="panel-desc">识别高频失分模式，避免盲目刷题重复踩坑</p>
              </div>
            </div>
            <div v-if="profile.errorDna.length" class="dna-list">
              <div v-for="e in profile.errorDna" :key="e.type" class="dna-row">
                <div class="dna-meta">
                  <span class="dna-name">{{ e.type }}</span>
                  <span class="dna-val num-tabular">{{ e.count }} 题（{{ e.ratio }}%）</span>
                </div>
                <div class="bar-track">
                  <div class="bar-fill bar-fill--dna" :style="{ width: `${Math.max(6, e.ratio)}%` }"></div>
                </div>
              </div>
            </div>
            <div v-else class="empty-note">当前学科视角暂无错题记录，表现非常稳健。</div>
          </div>
        </div>
      </section>

      <!-- 三、跨学科能力横向对比矩阵 -->
      <section v-if="profile.subjectMatrix?.length" class="paper-card panel-card matrix-section">
        <div class="panel-head">
          <div>
            <h3 class="panel-title">跨学科能力横向对比矩阵</h3>
            <p class="panel-desc">点击任意学科行即可立即切换全局研学视角</p>
          </div>
        </div>
        <div class="matrix-table-wrap">
          <table class="matrix-table num-tabular">
            <thead>
              <tr>
                <th>学科</th>
                <th>已析试卷</th>
                <th>题目 / 错题</th>
                <th>平均掌握度</th>
                <th>待复习</th>
                <th>头号薄弱靶点</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in profile.subjectMatrix"
                :key="row.subject"
                :class="{ active: subjectStore.activeSubject === row.subject }"
                @click="subjectStore.setActiveSubject(row.subject)"
              >
                <td><strong>{{ row.subjectName }}</strong></td>
                <td>{{ row.taskCount }} 份</td>
                <td>{{ row.questionCount }} 题 / <span class="red-txt">{{ row.wrongCount }} 错</span></td>
                <td>
                  <div class="mini-bar-cell">
                    <div class="bar-track" style="max-width: 110px">
                      <div
                        class="bar-fill"
                        :class="{ 'bar-fill--weak': row.avgMastery < 0.55, 'bar-fill--mid': row.avgMastery >= 0.55 && row.avgMastery < 0.75 }"
                        :style="{ width: `${Math.round(row.avgMastery * 100)}%` }"
                      ></div>
                    </div>
                    <span>{{ Math.round(row.avgMastery * 100) }}%</span>
                  </div>
                </td>
                <td>{{ row.dueReviewCount }} 题</td>
                <td><span class="kp-chip">{{ row.topWeakKp }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 三·五、近 90 天学习活跃度热力图（/analytics/study-heatmap） -->
      <StudyHeatmapCard />

      <!-- 四、持久化 7 日个性化提分攻坚处方 -->
      <section class="paper-card panel-card plan-section">
        <div class="panel-head">
          <div>
            <h3 class="panel-title">7 日个性化研学攻坚处方（持久化打卡）</h3>
            <p class="panel-desc">点击卡片实时记录打卡状态至数据库，形成周度闭环</p>
          </div>
          <span class="plan-progress num-tabular">
            已完成 {{ completedCount }} / 7 天 · 连续 {{ streakDays }} 天
          </span>
        </div>

        <div class="plan-grid">
          <button
            v-for="item in profile.studyPlan"
            :key="item.day"
            type="button"
            class="plan-card"
            :class="{ done: checkedDays[item.day] }"
            @click="toggleDay(item.day)"
          >
            <div class="plan-card__head">
              <span class="plan-day num-tabular">{{ item.day }}</span>
              <span class="plan-min num-tabular">{{ item.estMinutes }} min</span>
            </div>
            <div class="plan-focus">{{ item.focus }}</div>
            <p class="plan-action">{{ item.action }}</p>
            <div class="plan-foot">
              <span class="plan-kp">{{ item.targetKp }}</span>
              <CheckCircle2 :size="14" class="plan-check" />
            </div>
          </button>
        </div>
      </section>

    </template>

    <AdaptiveQuizDrawer
      v-model="quizOpen"
      :subject="subjectStore.activeSubject"
      @completed="loadAll"
    />

    <PracticeSheetDrawer v-model="sheetOpen" :subject="subjectStore.activeSubject" />
  </div>
</template>

<style scoped>
.header-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.hero-card {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(300px, 1fr);
  gap: 20px;
  padding: 22px 24px;
  margin-bottom: 18px;
}

.archetype-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
  font-size: 11.5px;
  font-weight: 600;
  margin-bottom: 10px;
}

.model-tag {
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 0 6px;
  border-radius: 4px;
  background: rgba(23, 24, 26, 0.09);
}

.hero-title-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.archetype-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 24px;
  font-weight: 600;
  color: var(--ink-primary);
  letter-spacing: -0.01em;
}

.readiness {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}

.readiness-ring {
  width: 42px;
  height: 42px;
  transform: rotate(-90deg);
}

.ring-track {
  fill: none;
  stroke: var(--bg-surface-inset);
  stroke-width: 3;
}

.ring-fill {
  fill: none;
  stroke: var(--ink-primary);
  stroke-width: 3;
  stroke-linecap: round;
  transition: stroke-dasharray 0.45s ease;
}

.readiness-meta {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.readiness-num {
  font-family: var(--font-serif);
  font-size: 19px;
  font-weight: 600;
  line-height: 1.1;
  color: var(--ink-primary);
}

.readiness-label {
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.archetype-tagline {
  margin: 8px 0 12px;
  font-size: 13.5px;
  color: var(--ink-secondary);
  line-height: 1.6;
}

.advice-strip {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 2px 0 2px 12px;
  border-left: 2.5px solid var(--ink-primary);
  font-size: 13px;
  color: var(--ink-primary);
  line-height: 1.6;
}

.advice-strip__icon {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--accent-indigo);
}

.structured-insights {
  margin-top: 14px;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0;
  border-top: 1px solid var(--border-strong);
}

.s-insight {
  padding: 12px 16px 4px 0;
  border: none;
  border-radius: 0;
  background: transparent;
}

.s-insight + .s-insight {
  padding-left: 16px;
  border-left: 1px solid var(--border-hairline);
}

.s-insight__head {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--ink-primary);
  margin-bottom: 4px;
}

.s-evidence {
  font-size: 10.5px;
  color: var(--accent-indigo);
  background: var(--brand-indigo-soft);
  padding: 1px 6px;
  border-radius: 4px;
}

.s-insight__detail {
  margin: 0;
  font-size: 11.8px;
  color: var(--ink-muted);
  line-height: 1.5;
}

.insights-list {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.insight-item {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.insight-icon {
  flex-shrink: 0;
  color: var(--accent-indigo);
}

.hero-right {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.hero-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0;
  border-top: 1px solid var(--border-strong);
  border-left: 1px solid var(--border-hairline);
}

.stat-box {
  padding: 12px 14px;
  border-radius: 0;
  background: transparent;
  border: none;
  border-right: 1px solid var(--border-hairline);
  border-bottom: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.stat-label {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.stat-value {
  font-size: 19px;
  font-weight: 700;
  color: var(--ink-primary);
}

.stat-sub {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.rhythm-card {
  padding: 2px 0 2px 12px;
  border-top: none;
  border-left: 2.5px solid var(--jade);
  background: transparent;
}

.rhythm-label {
  font-size: 11px;
  font-weight: 700;
  color: var(--jade);
}

.rhythm-text {
  margin: 3px 0 0;
  font-size: 12px;
  color: var(--ink-secondary);
  line-height: 1.5;
}

.analytics-grid {
  display: grid;
  grid-template-columns: minmax(320px, 0.95fr) minmax(0, 1.25fr);
  gap: 18px;
  margin-bottom: 18px;
}

.right-stack {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.panel-card {
  padding: 18px 20px;
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.head-links {
  display: flex;
  align-items: center;
  gap: 12px;
}

.panel-title {
  margin: 0;
  font-size: 15px;
  font-weight: 650;
  color: var(--ink-primary);
}

.panel-desc {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--ink-muted);
}

.radar-canvas {
  width: 100%;
  height: 245px;
}

.dim-legend {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 8px;
  padding-top: 10px;
  border-top: 1px solid var(--border-hairline);
}

.dim-row__top {
  display: flex;
  justify-content: space-between;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.dim-score {
  color: var(--accent-indigo);
}

.dim-basis {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.link-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: none;
  background: transparent;
  color: var(--accent-indigo);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}

.target-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.target-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.target-rank {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
  font-size: 11.5px;
  font-weight: 700;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.target-body {
  flex: 1;
  min-width: 0;
}

.target-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 5px;
}

.target-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
}

.target-code {
  font-size: 11px;
  font-family: var(--font-mono);
  color: var(--ink-muted);
}

.unlock-tag {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
  font-size: 11px;
  font-weight: 600;
}

.target-bar-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.bar-track {
  flex: 1;
  height: 6px;
  border-radius: 999px;
  background: var(--bg-surface-inset);
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  border-radius: 999px;
  background: var(--jade);
}

.bar-fill--weak {
  background: var(--vermilion);
}

.bar-fill--mid {
  background: var(--amber);
}

.bar-fill--dna {
  background: var(--brand-indigo);
}

.target-meta {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
}

.dna-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.dna-meta {
  display: flex;
  justify-content: space-between;
  font-size: 12.5px;
  margin-bottom: 4px;
}

.dna-name {
  font-weight: 600;
  color: var(--ink-primary);
}

.dna-val {
  color: var(--ink-muted);
}

.matrix-section,
.plan-section {
  margin-bottom: 18px;
}

.matrix-table-wrap {
  overflow-x: auto;
}

.matrix-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.8px;
}

.matrix-table th,
.matrix-table td {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border-hairline);
  text-align: left;
}

.matrix-table th {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-muted);
  background: var(--bg-canvas);
}

.matrix-table tbody tr {
  cursor: pointer;
}

.matrix-table tbody tr:hover {
  background: var(--bg-canvas);
}

.matrix-table tbody tr.active {
  background: var(--brand-indigo-soft);
}

.mini-bar-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.red-txt {
  color: var(--vermilion);
  font-weight: 600;
}

.kp-chip {
  font-size: 11.5px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
}

.plan-progress {
  font-size: 12px;
  font-weight: 600;
  color: var(--jade);
  background: var(--jade-soft);
  border: 1px solid var(--jade-border);
  padding: 3px 10px;
  border-radius: 999px;
}

.plan-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 10px;
}

.plan-card {
  text-align: left;
  padding: 12px 13px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.plan-card:hover {
  border-color: var(--border-strong);
  background: var(--bg-surface);
}

.plan-card.done {
  border-color: var(--jade-border);
  background: var(--jade-soft);
}

.plan-card__head {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  font-weight: 700;
  color: var(--ink-muted);
}

.plan-focus {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--ink-primary);
}

.plan-action {
  margin: 0;
  font-size: 12px;
  color: var(--ink-secondary);
  line-height: 1.5;
  flex: 1;
}

.plan-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 6px;
  border-top: 1px dashed var(--border-hairline);
  font-size: 11px;
  color: var(--ink-muted);
}

.plan-check {
  color: var(--ink-subtle);
}

.plan-card.done .plan-check {
  color: var(--jade);
}

.empty-note {
  font-size: 13px;
  color: var(--ink-muted);
  padding: 12px 0;
}

@media (max-width: 1080px) {
  .hero-card,
  .analytics-grid,
  .structured-insights {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .matrix-table {
    min-width: 540px;
  }
  .matrix-table th,
  .matrix-table td {
    white-space: nowrap;
  }
}
</style>