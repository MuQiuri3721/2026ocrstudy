<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onActivated, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import LoadErrorState from '@/components/LoadErrorState.vue'
import { useLoadError } from '@/composables/useLoadError'
import {
  ArrowRight,
  Brain,
  CheckCircle2,
  Compass,
  FileText,
  GitBranch,
  PlayCircle,
  Sparkles
} from 'lucide-vue-next'
import type { EChartsType } from '@/utils/echarts'
import { CHART_INK, autoResize, initChart } from '@/utils/chart'
import { api } from '@/api/client'
import { formatDayLabel } from '@/utils/displayLabels'
import StudyHeatmapCard from '@/components/StudyHeatmapCard.vue'
import InteractiveGradientCard from '@/components/motion/InteractiveGradientCard.vue'
import GlassTabs from '@/components/motion/GlassTabs.vue'
import AvatarStatusPicker from '@/components/motion/AvatarStatusPicker.vue'
import { useSubjectStore } from '@/stores/subject'
import type { LearnerProfileOverview } from '@/types/domain'

const AdaptiveQuizDrawer = defineAsyncComponent(() => import('@/components/AdaptiveQuizDrawer.vue'))
const PracticeSheetDrawer = defineAsyncComponent(() => import('@/components/PracticeSheetDrawer.vue'))

const router = useRouter()
const subjectStore = useSubjectStore()

const loading = ref(true)
const quizOpen = ref(false)
const sheetOpen = ref(false)
const rightTab = ref<'targets' | 'dna' | 'insights'>('targets')
const bottomTab = ref<'plan' | 'heatmap' | 'matrix'>('plan')

const profile = ref<LearnerProfileOverview | null>(null)
const checkedDays = ref<Record<string, boolean>>({})
const streakDays = ref(0)

const radarEl = ref<HTMLDivElement | null>(null)
let radarChart: EChartsType | null = null

const completedCount = computed(() => Object.values(checkedDays.value).filter(Boolean).length)
const leverageCount = computed(() => profile.value?.leverageTargets?.length ?? 0)

async function toggleDay(dayKey: string) {
  const prevVal = !!checkedDays.value[dayKey]
  const nextVal = !prevVal
  checkedDays.value = { ...checkedDays.value, [dayKey]: nextVal }
  try {
    const res = await api.checkinStudyPlan(subjectStore.activeSubject, dayKey, nextVal)
    checkedDays.value = res.planCheckins || checkedDays.value
    streakDays.value = res.streakDays ?? completedCount.value
    toast.success(nextVal ? `${dayKey} 攻坚任务已打卡入库` : `已取消 ${dayKey} 打卡`)
  } catch (err) {
    checkedDays.value = { ...checkedDays.value, [dayKey]: prevVal }
    toast.error(err instanceof Error ? err.message : '打卡保存失败，已恢复原状态')
  }
}

function renderRadar() {
  if (!radarEl.value || !profile.value) return
  if (!radarEl.value.clientWidth || !radarEl.value.clientHeight) return
  radarChart = initChart(radarEl.value, radarChart)
  const dims = profile.value.dimensions
  radarChart.setOption({
    tooltip: { trigger: 'item' },
    radar: {
      radius: '64%',
      splitNumber: 5,
      axisName: { color: '#9DB4CC', fontSize: 11 },
      splitLine: { lineStyle: { color: CHART_INK.hairline } },
      splitArea: { areaStyle: { color: ['rgba(75, 163, 227, 0.02)', 'rgba(75, 163, 227, 0.05)'] } },
      axisLine: { lineStyle: { color: CHART_INK.hairline } },
      indicator: dims.map((d) => ({ name: d.name, max: 100 }))
    },
    series: [
      {
        name: '五维认知评估',
        type: 'radar',
        symbol: 'circle',
        symbolSize: 5,
        lineStyle: { color: '#4BA3E3', width: 2 },
        itemStyle: { color: '#4BA3E3', borderColor: '#141E2B', borderWidth: 1.5 },
        areaStyle: { color: 'rgba(75, 163, 227, 0.16)' },
        data: [{ value: dims.map((d) => d.score), name: profile.value.archetype.title }]
      }
    ]
  })
}

/* 画像拉不到时雷达/靶点/错因全是空态文案，会被读成「这个学科没有数据」 */
const { error: loadError, capture: captureLoadError, clear: clearLoadError } = useLoadError('加载个人认知画像失败')

async function loadAll() {
  loading.value = true
  clearLoadError()
  try {
    const p = await api.getLearnerProfile(subjectStore.activeSubject)
    profile.value = p
    checkedDays.value = p.planCheckins || {}
    streakDays.value = p.streakDays ?? Object.values(checkedDays.value).filter(Boolean).length
    await nextTick()
    renderRadar()
  } catch (err) {
    captureLoadError(err, '加载个人认知画像失败')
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

let profileActivatedOnce = false

onMounted(() => {
  loadAll()
  window.addEventListener('resize', handleResize)
  stopObserve = autoResize(radarEl.value, handleResize)
})

onActivated(() => {
  if (!profileActivatedOnce) {
    profileActivatedOnce = true
    return
  }
  loadAll()
  window.addEventListener('resize', handleResize)
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  stopObserve?.()
  radarChart?.dispose()
  radarChart = null
})
</script>

<template>
  <div class="page-container is-fill" v-loading="loading">
    <LoadErrorState
      v-if="!loading && loadError"
      style="margin-bottom: 14px"
      :message="loadError"
      title="个人认知画像没能加载出来"
      @retry="loadAll()"
    />
    <header class="page-header">
      <div>
        <h1 class="page-header__title">个人认知画像 · {{ subjectStore.activeLabel }}</h1>
        <p class="page-header__subtitle">
          五维认知原型、高杠杆靶点、错因基因与 7 日攻坚处方集中管理。
        </p>
      </div>
      <div class="header-actions">
        <el-button size="small" @click="sheetOpen = true">
          <FileText :size="13" style="margin-right: 5px" />复习卷 / Anki
        </el-button>
        <el-button size="small" @click="quizOpen = true">
          <PlayCircle :size="13" style="margin-right: 5px" />AI 靶向微测验
        </el-button>
        <el-button size="small" type="primary" @click="router.push('/knowledge')">
          双链知识库<ArrowRight :size="13" style="margin-left: 5px" />
        </el-button>
      </div>
    </header>

    <template v-if="profile">
      <!-- 1. 紧凑主画像条（告别冗长文字堆叠） -->
      <InteractiveGradientCard class="hero-wrap">
        <section class="hero-compact">
          <div class="hero-left">
            <div class="readiness">
              <svg class="readiness-ring" viewBox="0 0 48 48" aria-hidden="true">
                <circle cx="24" cy="24" r="20" class="ring-track" />
                <circle
                  cx="24"
                  cy="24"
                  r="20"
                  class="ring-fill"
                  :stroke-dasharray="`${(profile.archetype.readinessIndex / 100) * 125.6} 125.6`"
                />
              </svg>
              <span class="readiness-num num-tabular">{{ profile.archetype.readinessIndex }}</span>
            </div>
            <div class="hero-copy">
              <div class="hero-title-line">
                <h2 class="archetype-title">{{ profile.archetype.title }}</h2>
                <span class="archetype-pill"><Brain :size="11" />元认知原型</span>
                <AvatarStatusPicker />
              </div>
              <p class="archetype-tagline">{{ profile.archetype.tagline }}</p>
              <div class="motto-line">
                <Compass :size="13" class="motto-icon" />
                <span>{{ profile.insight?.motto || profile.archetype.advice }}</span>
              </div>
            </div>
          </div>

          <div class="hero-metrics num-tabular">
            <div class="m-item">
              <span>累计试卷</span>
              <strong>{{ profile.stats.totalTasks }} 份</strong>
              <em>{{ profile.stats.totalQuestions }} 题</em>
            </div>
            <div class="m-item">
              <span>平均掌握</span>
              <strong class="c-blue">{{ Math.round(profile.stats.avgMastery * 100) }}%</strong>
              <em>错/半对 {{ profile.stats.wrongOrHalfCount }}</em>
            </div>
            <div class="m-item">
              <span>FSRS 稳定</span>
              <strong class="c-teal">{{ profile.stats.avgFsrsStability }} 天</strong>
              <em>待复习 {{ profile.stats.dueReviewCount }}</em>
            </div>
            <div class="m-item">
              <span>本周打卡</span>
              <strong>{{ completedCount }} / 7</strong>
              <em>{{ leverageCount }} 个靶点</em>
            </div>
          </div>
        </section>
      </InteractiveGradientCard>

      <!-- 2. 核心 5:7 Bento：左五维雷达 + 右 3 页签焦点区 -->
      <section class="profile-grid">
        <div class="panel">
          <div class="panel-head">
            <h3 class="panel-title">五维认知能力雷达</h3>
            <span class="panel-meta">确定性公式评估</span>
          </div>
          <div ref="radarEl" class="radar-canvas" />
          <div class="dim-chips num-tabular">
            <div v-for="d in profile.dimensions" :key="d.name" class="dim-chip" :title="d.basis">
              <span>{{ d.name }}</span>
              <strong>{{ d.score }}</strong>
            </div>
          </div>
        </div>

        <div class="panel">
          <div class="panel-head">
            <GlassTabs
              :model-value="rightTab"
              :options="[
                { value: 'targets', label: '高杠杆靶点', badge: leverageCount },
                { value: 'dna', label: '错因基因 DNA' },
                { value: 'insights', label: 'AI 导师证据评语' }
              ]"
              size="sm"
              @update:model-value="(v) => (rightTab = v as typeof rightTab)"
            />
            <button type="button" class="link-btn" @click="quizOpen = true">
              <PlayCircle :size="12" />靶向特训
            </button>
          </div>

          <!-- Tab A: 高杠杆靶点 -->
          <div v-if="rightTab === 'targets'" class="target-list">
            <div v-for="(t, i) in profile.leverageTargets" :key="t.kpCode" class="target-row">
              <span class="target-rank num-tabular">0{{ i + 1 }}</span>
              <div class="target-body">
                <div class="target-head">
                  <span class="target-name">{{ t.kpName }}</span>
                  <span v-if="t.downstreamCount > 0" class="unlock-tag">
                    <GitBranch :size="10" />解锁 {{ t.downstreamCount }} 考点
                  </span>
                  <span class="target-meta num-tabular">{{ Math.round(t.mastery * 100) }}%</span>
                </div>
                <div class="bar-track">
                  <div
                    class="bar-fill"
                    :class="{ 'bar-fill--weak': t.mastery < 0.55, 'bar-fill--mid': t.mastery >= 0.55 && t.mastery < 0.75 }"
                    :style="{ width: `${Math.round(t.mastery * 100)}%` }"
                  />
                </div>
              </div>
            </div>
            <div v-if="!profile.leverageTargets.length" class="empty-note">
              当前学科暂无高杠杆靶点数据，完成一次试卷归因后自动排序生成。
            </div>
          </div>

          <!-- Tab B: 错因基因 -->
          <div v-else-if="rightTab === 'dna'" class="dna-list">
            <template v-if="profile.errorDna.length">
              <div v-for="e in profile.errorDna" :key="e.type" class="dna-row">
                <div class="dna-meta">
                  <span class="dna-name">{{ e.type }}</span>
                  <span class="dna-val num-tabular">{{ e.count }} 题 · {{ e.ratio }}%</span>
                </div>
                <div class="bar-track">
                  <div class="bar-fill bar-fill--dna" :style="{ width: `${Math.max(6, e.ratio)}%` }" />
                </div>
              </div>
            </template>
            <div v-else class="empty-note">当前学科视角暂无错题记录，表现非常稳健。</div>
          </div>

          <!-- Tab C: AI 证据评语与复习节律 -->
          <div v-else class="insights-wrap">
            <div v-if="profile.insight?.reviewRhythm" class="rhythm-strip">
              <strong>推荐复习节律：</strong>{{ profile.insight.reviewRhythm }}
            </div>
            <div v-if="profile.insight?.insights?.length" class="s-list">
              <div v-for="(item, idx) in profile.insight.insights" :key="idx" class="s-item">
                <div class="s-head">
                  <Sparkles :size="12" class="c-blue" />
                  <strong>{{ item.title }}</strong>
                  <span class="s-ev num-tabular">{{ item.evidence }}</span>
                </div>
                <p>{{ item.detail }}</p>
              </div>
            </div>
            <div v-else-if="profile.aiInsights?.length" class="s-list">
              <div v-for="(tip, idx) in profile.aiInsights" :key="idx" class="s-item">
                <p>{{ tip }}</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- 3. 底部统一 3 页签面板：7 日处方 / 90 天热力图 / 跨学科矩阵 -->
      <section class="panel bottom-panel">
        <div class="panel-head bottom-head">
          <GlassTabs
            :model-value="bottomTab"
            :options="[
              { value: 'plan', label: '7 日攻坚处方', badge: `${completedCount}/7` },
              { value: 'heatmap', label: '近 90 天学习活跃度' },
              ...(profile.subjectMatrix?.length
                ? [{ value: 'matrix', label: '跨学科能力矩阵', badge: profile.subjectMatrix.length }]
                : [])
            ]"
            size="sm"
            @update:model-value="(v) => (bottomTab = v as typeof bottomTab)"
          />
          <span v-if="bottomTab === 'plan'" class="plan-badge num-tabular">
            已完成 {{ completedCount }} / 7 天 · 连续 {{ streakDays }} 天
          </span>
        </div>

        <!-- 7 日处方 -->
        <div v-if="bottomTab === 'plan'" class="plan-grid">
          <button
            v-for="item in profile.studyPlan"
            :key="item.day"
            type="button"
            class="plan-card"
            :class="{ done: checkedDays[item.day] }"
            @click="toggleDay(item.day)"
          >
            <div class="plan-card__head">
              <span class="plan-day num-tabular">{{ formatDayLabel(item.day) }}</span>
              <span class="plan-min num-tabular">{{ item.estMinutes }}m</span>
            </div>
            <div class="plan-focus">{{ item.focus }}</div>
            <p class="plan-action">{{ item.action }}</p>
            <div class="plan-foot">
              <span class="plan-kp">{{ item.targetKp }}</span>
              <CheckCircle2 :size="13" class="plan-check" />
            </div>
          </button>
        </div>

        <!-- 90 天学习热力图 -->
        <div v-else-if="bottomTab === 'heatmap'" class="heatmap-slot">
          <StudyHeatmapCard />
        </div>

        <!-- 跨学科能力矩阵 -->
        <div v-else-if="bottomTab === 'matrix' && profile.subjectMatrix?.length" class="matrix-table-wrap">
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
                <td>{{ row.questionCount }} 题 / <span class="c-coral">{{ row.wrongCount }} 错</span></td>
                <td>
                  <div class="mini-bar-cell">
                    <div class="bar-track" style="max-width: 100px">
                      <div
                        class="bar-fill"
                        :class="{ 'bar-fill--weak': row.avgMastery < 0.55, 'bar-fill--mid': row.avgMastery >= 0.55 && row.avgMastery < 0.75 }"
                        :style="{ width: `${Math.round(row.avgMastery * 100)}%` }"
                      />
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
.c-blue {
  color: #5faee3;
}
.c-teal {
  color: #3da599;
}
.c-coral {
  color: #e07a84;
}

.hero-wrap {
  margin-bottom: 14px;
  width: 100%;
  max-width: 100%;
  min-width: 0;
}

.hero-compact {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr);
  gap: 20px;
  align-items: center;
  padding: 16px 20px;
  min-width: 0;
  max-width: 100%;
  box-sizing: border-box;
}

.hero-left {
  display: flex;
  align-items: center;
  gap: 16px;
  min-width: 0;
}

.readiness {
  position: relative;
  width: 58px;
  height: 58px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.readiness-ring {
  width: 58px;
  height: 58px;
  transform: rotate(-90deg);
}

.ring-track {
  fill: none;
  stroke: #131d2a;
  stroke-width: 4.5;
}

.ring-fill {
  fill: none;
  stroke: #4ba3e3;
  stroke-width: 4.5;
  stroke-linecap: round;
}

.readiness-num {
  position: absolute;
  font-size: 16px;
  font-weight: 700;
  color: var(--ink-primary);
}

.hero-copy {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.hero-title-line {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.archetype-title {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  color: var(--ink-primary);
}

.archetype-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 7px;
  border-radius: 4px;
  font-size: 10.5px;
  color: #5faee3;
  background: rgba(75, 163, 227, 0.14);
  border: 1px solid rgba(75, 163, 227, 0.28);
}

.model-tag {
  font-family: var(--font-mono);
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(16, 26, 38, 0.7);
  color: var(--ink-muted);
}

.archetype-tagline {
  margin: 0;
  font-size: 12px;
  color: var(--ink-secondary);
}

.motto-line {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.motto-icon {
  color: #4ba3e3;
  flex-shrink: 0;
}

.hero-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  border-left: 1px solid var(--border-hairline);
  padding-left: 16px;
  gap: 10px;
  min-width: 0;
  max-width: 100%;
}

.m-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.m-item span {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.m-item strong {
  font-size: 16px;
  font-weight: 700;
  color: var(--ink-primary);
}

.m-item em {
  font-style: normal;
  font-size: 11.5px;
  color: var(--ink-muted);
}

/* 核心 5:7 网格 */
.profile-grid {
  display: grid;
  grid-template-columns: 5fr 7fr;
  gap: 14px;
  margin-bottom: 14px;
}

.panel {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 8px;
  padding: 14px 16px;
  min-width: 0;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.panel-title {
  margin: 0;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.panel-meta {
  font-size: 11px;
  color: var(--ink-subtle);
}

.seg-tabs {
  display: inline-flex;
  gap: 3px;
  padding: 3px;
  border-radius: 6px;
  background: #141e2b;
  border: 1px solid var(--border-hairline);
}

.seg-tabs button {
  padding: 4px 10px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--ink-muted);
  font-size: 11.5px;
  font-weight: 500;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.seg-tabs button.active {
  background: rgba(75, 163, 227, 0.2);
  color: var(--ink-primary);
  font-weight: 600;
}

.link-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: none;
  background: transparent;
  color: #5faee3;
  font-size: 11.5px;
  font-weight: 500;
  cursor: pointer;
}

.link-btn:hover {
  color: var(--ink-primary);
}

.radar-canvas {
  width: 100%;
  height: 205px;
}

.dim-chips {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 6px;
  margin-top: 8px;
}

.dim-chip {
  padding: 6px 6px;
  border-radius: 6px;
  background: rgba(16, 26, 38, 0.65);
  border: 1px solid var(--border-hairline);
  text-align: center;
}

.dim-chip span {
  display: block;
  font-size: 10px;
  color: var(--ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.dim-chip strong {
  font-size: 13px;
  color: #5faee3;
}

/* 靶点与 DNA */
.target-list,
.dna-list,
.s-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.target-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.target-rank {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-subtle);
  width: 20px;
}

.target-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.target-head,
.dna-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}

.target-name,
.dna-name {
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.unlock-tag {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 1px 6px;
  border-radius: 4px;
  font-size: 10px;
  background: rgba(75, 163, 227, 0.14);
  color: #5faee3;
  white-space: nowrap;
}

.target-meta,
.dna-val {
  margin-left: auto;
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
}

.bar-track {
  width: 100%;
  height: 6px;
  border-radius: 3px;
  background: #131d2a;
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  border-radius: 3px;
  background: #4ba3e3;
}

.bar-fill--weak {
  background: #d96b76;
}

.bar-fill--mid {
  background: #d4a24c;
}

.bar-fill--dna {
  background: #4ba3e3;
}

.rhythm-strip {
  padding: 8px 11px;
  border-radius: 6px;
  background: rgba(75, 163, 227, 0.1);
  border: 1px solid rgba(75, 163, 227, 0.25);
  font-size: 12px;
  color: var(--ink-secondary);
  margin-bottom: 10px;
}

.s-item {
  padding: 8px 11px;
  border-radius: 6px;
  background: rgba(16, 26, 38, 0.6);
  border: 1px solid var(--border-hairline);
}

.s-head {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--ink-primary);
}

.s-ev {
  margin-left: auto;
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.s-item p {
  margin: 4px 0 0;
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--ink-muted);
}

.empty-note {
  font-size: 12px;
  color: var(--ink-muted);
  padding: 12px 0;
}

/* 底部统一面板 */
.bottom-head {
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border-hairline);
}

.plan-badge {
  font-size: 11.5px;
  color: #3da599;
}

.plan-grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 8px;
}

/* 底部处方面板吃掉剩余高度，让页面铺到画布底部；内容超高时不收缩，交给主画布滚动 */
.bottom-panel {
  display: flex;
  flex-direction: column;
  flex: 1 0 auto;
  min-height: 0;
}

.bottom-panel > .plan-grid {
  flex: 1 0 auto;
}

.plan-card {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 10px;
  border-radius: 7px;
  border: 1px solid var(--border-hairline);
  background: rgba(16, 26, 38, 0.6);
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.plan-card:hover {
  border-color: rgba(75, 163, 227, 0.45);
}

.plan-card.done {
  border-color: rgba(61, 165, 153, 0.5);
  background: rgba(61, 165, 153, 0.1);
}

.plan-card__head {
  display: flex;
  justify-content: space-between;
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.plan-day {
  font-weight: 700;
  color: #5faee3;
}

.plan-focus {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
  line-height: 1.35;
}

.plan-action {
  margin: 0;
  font-size: 11px;
  line-height: 1.45;
  color: var(--ink-muted);
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.plan-foot {
  margin-top: auto;
  padding-top: 6px;
  border-top: 1px solid rgba(41, 61, 84, 0.5);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.plan-kp {
  font-size: 10px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.plan-check {
  color: var(--ink-subtle);
  flex-shrink: 0;
}

.plan-card.done .plan-check {
  color: #3da599;
}

.heatmap-slot :deep(.heatmap-card) {
  border: none;
  background: transparent;
  box-shadow: none;
  padding: 0;
}

.matrix-table-wrap {
  overflow-x: auto;
}

.matrix-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
}

.matrix-table th {
  text-align: left;
  padding: 7px 10px 7px 0;
  font-size: 11px;
  color: var(--ink-subtle);
  border-bottom: 1px solid var(--border-hairline);
}

.matrix-table td {
  padding: 9px 10px 9px 0;
  color: var(--ink-secondary);
  border-bottom: 1px solid rgba(41, 61, 84, 0.45);
}

.matrix-table tbody tr {
  cursor: pointer;
}

.matrix-table tbody tr:hover td,
.matrix-table tbody tr.active td {
  background: rgba(75, 163, 227, 0.08);
}

.mini-bar-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.kp-chip {
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 4px;
  background: rgba(16, 26, 38, 0.8);
  border: 1px solid var(--border-hairline);
  color: var(--ink-secondary);
}

@media (max-width: 1160px) {
  .hero-compact,
  .profile-grid {
    grid-template-columns: 1fr;
  }
  .hero-metrics {
    border-left: none;
    padding-left: 0;
    border-top: 1px solid var(--border-hairline);
    padding-top: 12px;
  }
  .plan-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .hero-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px 12px;
  }
  .m-item strong {
    font-size: 15px;
  }
  .plan-grid {
    grid-template-columns: 1fr;
  }
  .dim-chips {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .page-header__eyebrow,
  .page-header__title,
  .page-header__subtitle {
    display: none;
  }
  .panel {
    padding: 12px;
  }
  .bottom-head :deep(.glass-tabs) {
    width: 100%;
  }
  .bottom-head :deep(.glass-tabs__btn) {
    flex: 1 1 auto;
    justify-content: center;
    padding: 5px 6px;
    font-size: 11px;
    gap: 3px;
  }
  .bottom-head :deep(.glass-tabs__badge) {
    font-size: 9.5px;
    padding: 0 4px;
  }
}
</style>
