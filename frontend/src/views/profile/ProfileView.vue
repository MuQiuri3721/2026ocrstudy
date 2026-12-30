<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import LoadErrorState from '@/components/LoadErrorState.vue'
import { useLoadError } from '@/composables/useLoadError'
import {
  ArrowRight,
  Brain,
  Check,
  Compass,
  FileText,
  GitBranch,
  PlayCircle,
  Sparkles
} from 'lucide-vue-next'
import type { EChartsType } from '@/utils/echarts'
import { CHART_INK, autoResize, initChart } from '@/utils/chart'
import { api } from '@/api/client'
import { createScopedRequest } from '@/utils/scopedRequest'
import { formatDayLabel, sanitizeProfileNarrative } from '@/utils/displayLabels'
import StudyHeatmapCard from '@/components/StudyHeatmapCard.vue'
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
const rightTab = ref<'targets' | 'dna'>('targets')
const bottomTab = ref<'plan' | 'heatmap' | 'matrix'>('plan')

const profile = ref<LearnerProfileOverview | null>(null)
const checkedDays = ref<Record<string, boolean>>({})
const streakDays = ref(0)

const radarEl = ref<HTMLDivElement | null>(null)
let radarChart: EChartsType | null = null

const completedCount = computed(() => Object.values(checkedDays.value).filter(Boolean).length)
const leverageCount = computed(() => profile.value?.leverageTargets?.length ?? 0)
const planProgressPct = computed(() => {
  const total = Math.max(1, profile.value?.studyPlan?.length || 7)
  return Math.max(0, Math.min(100, Math.round((completedCount.value / total) * 100)))
})

const savingDays = new Set<string>()

async function toggleDay(dayKey: string) {
  if (savingDays.has(dayKey)) return
  savingDays.add(dayKey)
  const reqSubject = subjectStore.activeSubject
  const prevVal = !!checkedDays.value[dayKey]
  const nextVal = !prevVal
  checkedDays.value = { ...checkedDays.value, [dayKey]: nextVal }
  try {
    const res = await api.checkinStudyPlan(reqSubject, dayKey, nextVal)
    if (subjectStore.activeSubject !== reqSubject) return
    checkedDays.value = res.planCheckins || checkedDays.value
    streakDays.value = res.streakDays ?? completedCount.value
    toast.success(nextVal ? `${dayKey} 攻坚任务已打卡入库` : `已取消 ${dayKey} 打卡`)
  } catch (err) {
    if (subjectStore.activeSubject === reqSubject) {
      checkedDays.value = { ...checkedDays.value, [dayKey]: prevVal }
      toast.error(err instanceof Error ? err.message : '打卡保存失败，已恢复原状态')
    }
  } finally {
    savingDays.delete(dayKey)
  }
}

function renderRadar() {
  if (!radarEl.value || !profile.value) return
  if (!radarEl.value.clientWidth || !radarEl.value.clientHeight) return
  stopObserve?.()
  stopObserve = autoResize(radarEl.value, handleResize)
  radarChart = initChart(radarEl.value, radarChart)
  const dims = profile.value.dimensions
  radarChart.setOption({
    tooltip: {
      trigger: 'item',
      backgroundColor: 'rgba(11, 18, 29, 0.96)',
      borderColor: 'rgba(148, 163, 184, 0.25)',
      textStyle: { color: '#e2e8f0', fontSize: 12 }
    },
    radar: {
      radius: '68%',
      splitNumber: 4,
      axisName: { color: '#cbd5e1', fontSize: 11.5, fontWeight: 500 },
      splitLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.16)' } },
      splitArea: { areaStyle: { color: ['rgba(56, 189, 248, 0.015)', 'rgba(56, 189, 248, 0.04)'] } },
      axisLine: { lineStyle: { color: CHART_INK.hairline } },
      indicator: dims.map((d) => ({ name: d.name, max: 100 }))
    },
    series: [
      {
        name: '五维认知评估',
        type: 'radar',
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { color: '#38bdf8', width: 2 },
        itemStyle: { color: '#f8fafc', borderColor: '#38bdf8', borderWidth: 2 },
        areaStyle: { color: 'rgba(56, 189, 248, 0.2)' },
        data: [{ value: dims.map((d) => d.score), name: profile.value.archetype.title }]
      }
    ]
  })
}

const { error: loadError, capture: captureLoadError, clear: clearLoadError } = useLoadError('加载个人认知画像失败')

const profileRequest = createScopedRequest(() => subjectStore.activeSubject)

function loadAll() {
  return profileRequest.run(async (subject, isCurrent) => {
    loading.value = true
    clearLoadError()
    try {
      const p = await api.getLearnerProfile(subject)
      if (!isCurrent()) return
      profile.value = p
      checkedDays.value = p.planCheckins || {}
      streakDays.value = p.streakDays ?? Object.values(checkedDays.value).filter(Boolean).length
      await nextTick()
      if (isCurrent()) renderRadar()
    } catch (err) {
      if (!isCurrent()) return
      profile.value = null
      captureLoadError(err, '加载个人认知画像失败')
      toast.error(err instanceof Error ? err.message : '加载个人认知画像失败')
    } finally {
      if (isCurrent()) loading.value = false
    }
  })
}

let stopObserve: (() => void) | null = null

function handleResize() {
  radarChart?.resize()
}

let profileActive = true

watch(
  () => subjectStore.activeSubject,
  () => {
    if (profileActive) void loadAll()
  }
)

let profileActivatedOnce = false

onMounted(() => {
  profileActive = true
  loadAll()
  window.addEventListener('resize', handleResize)
})

onActivated(() => {
  profileActive = true
  if (!profileActivatedOnce) {
    profileActivatedOnce = true
    return
  }
  loadAll()
  window.addEventListener('resize', handleResize)
})

onDeactivated(() => {
  profileActive = false
  window.removeEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  profileActive = false
  profileRequest.invalidate()
  window.removeEventListener('resize', handleResize)
  stopObserve?.()
  radarChart?.dispose()
  radarChart = null
})
</script>

<template>
  <div class="page-container is-fill pf-dossier" v-loading="loading">
    <!-- 蒙版大气层：极坐标刻度网（radial-gradient 融边）+ SVG feTurbulence 胶片颗粒 -->
    <div class="pf-atmo" aria-hidden="true">
      <div class="pf-atmo__reticle" />
      <div class="pf-atmo__glow" />
      <div class="pf-atmo__grain" />
    </div>

    <LoadErrorState
      v-if="!loading && loadError"
      style="margin-bottom: 14px; position: relative; z-index: 2"
      :message="loadError"
      title="个人认知画像没能加载出来"
      @retry="loadAll()"
    />

    <!-- 紧凑杂志刊头 -->
    <header class="pf-mast">
      <div class="pf-mast__left">
        <span class="pf-mast__label">认知档案 · {{ subjectStore.activeLabel }}</span>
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
      <!-- 1. 无边界跨页首屏：左杂志刊头与光学刻度环 + 右悬浮五维雷达 -->
      <section class="pf-spread" aria-label="元认知原型与五维能力">
        <div class="pf-spread__copy">
          <div class="pf-identity-row">
            <span class="pf-identity-tag"><Brain :size="12" />元认知原型</span>
            <AvatarStatusPicker />
          </div>

          <h1 class="pf-headline">{{ profile.archetype.title }}</h1>
          <p class="pf-tagline">{{ profile.archetype.tagline }}</p>

          <blockquote class="pf-quote">
            <Compass :size="14" class="pf-quote__icon" />
            <span>{{ profile.insight?.motto || profile.archetype.advice }}</span>
          </blockquote>

          <!-- 开放式排印指标刻度（无盒框，仅光学圆环 + 发丝竖线分隔） -->
          <div class="pf-telemetry num-tabular">
            <div class="pf-tele-ring">
              <div
                class="pf-optical-ring"
                :style="{ '--pct': `${Math.max(0, Math.min(100, profile.archetype.readinessIndex))}%` }"
              >
                <strong>{{ profile.archetype.readinessIndex }}</strong>
              </div>
              <div class="pf-tele-copy">
                <span>备考就绪度</span>
                <em>综合指数 / 100</em>
              </div>
            </div>

            <div class="pf-tele-item">
              <span>平均掌握</span>
              <strong class="c-blue">{{ Math.round(profile.stats.avgMastery * 100) }}<small>%</small></strong>
              <em>错/半对 {{ profile.stats.wrongOrHalfCount }} 题</em>
            </div>

            <div class="pf-tele-item">
              <span>累计试卷</span>
              <strong>{{ profile.stats.totalTasks }}<small>份</small></strong>
              <em>共 {{ profile.stats.totalQuestions }} 题</em>
            </div>

            <div class="pf-tele-item">
              <span>FSRS 稳定</span>
              <strong class="c-teal">{{ profile.stats.avgFsrsStability }}<small>天</small></strong>
              <em class="is-alert">待复习 {{ profile.stats.dueReviewCount }} 题</em>
            </div>
          </div>
        </div>

        <!-- 右侧无框悬浮五维雷达（conic-gradient 蒙版光圈衬底） -->
        <div class="pf-spread__radar">
          <div class="pf-radar-stage">
            <div class="pf-radar-halo" aria-hidden="true" />
            <div ref="radarEl" class="pf-radar-canvas" />
          </div>
          <div class="pf-dim-strip num-tabular">
            <div v-for="d in profile.dimensions" :key="d.name" class="pf-dim-item" :title="d.basis">
              <span>{{ d.name }}</span>
              <strong>{{ d.score }}</strong>
            </div>
          </div>
        </div>
      </section>

      <!-- 2. 横贯式 7 日攻坚地铁轨道 / 90 天活跃轨迹 / 跨学科矩阵 -->
      <section class="pf-campaign">
        <div class="pf-section-head">
          <GlassTabs
            :model-value="bottomTab"
            :options="[
              { value: 'plan', label: '7 日攻坚轨道', badge: `${completedCount}/7` },
              { value: 'heatmap', label: '近 90 天学习活跃度' },
              ...(profile.subjectMatrix?.length
                ? [{ value: 'matrix', label: '跨学科能力矩阵', badge: profile.subjectMatrix.length }]
                : [])
            ]"
            size="sm"
            @update:model-value="(v) => (bottomTab = v as typeof bottomTab)"
          />
          <span v-if="bottomTab === 'plan'" class="pf-streak-readout num-tabular">
            已完成 <b>{{ completedCount }} / 7</b> 天 · 连续 <b>{{ streakDays }}</b> 天
          </span>
        </div>

        <!-- 7 日攻坚轨道（光轨 + 斜切角站点票） -->
        <div v-if="bottomTab === 'plan'" class="pf-rail-wrap">
          <div class="pf-rail-track" aria-hidden="true">
            <div class="pf-rail-fill" :style="{ width: `${planProgressPct}%` }" />
          </div>

          <div class="pf-stations">
            <div
              v-for="item in profile.studyPlan"
              :key="item.day"
              class="pf-station-slot"
              :class="{ 'is-done': checkedDays[item.day] }"
            >
              <span class="pf-station__node" aria-hidden="true" @click="toggleDay(item.day)">
                <Check v-if="checkedDays[item.day]" :size="10" :stroke-width="3" />
              </span>
              <button
                type="button"
                class="pf-station"
                :class="{ 'is-done': checkedDays[item.day] }"
                @click="toggleDay(item.day)"
              >
                <div class="pf-station__top num-tabular">
                  <span class="pf-station__day">{{ formatDayLabel(item.day) }}</span>
                  <span class="pf-station__min">{{ item.estMinutes }}m</span>
                </div>
                <div class="pf-station__focus">{{ item.focus }}</div>
                <p class="pf-station__action">{{ item.action }}</p>
                <span class="pf-station__kp">{{ item.targetKp }}</span>
              </button>
            </div>
          </div>
        </div>

        <!-- 90 天热力图 -->
        <div v-else-if="bottomTab === 'heatmap'" class="pf-open-slot">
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
                    <div class="pf-bar-track" style="max-width: 110px">
                      <div
                        class="pf-bar-fill"
                        :class="{ 'is-weak': row.avgMastery < 0.55, 'is-mid': row.avgMastery >= 0.55 && row.avgMastery < 0.75 }"
                        :style="{ width: `${Math.round(row.avgMastery * 100)}%` }"
                      />
                    </div>
                    <span>{{ Math.round(row.avgMastery * 100) }}%</span>
                  </div>
                </td>
                <td>{{ row.dueReviewCount }} 题</td>
                <td><span class="pf-kp-tag">{{ row.topWeakKp }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 3. 非对称编辑双栏：左技术台账（切角标号）+ 右常驻斜切角 AI 导师批注 -->
      <section class="pf-columns">
        <div class="pf-col-ledger">
          <div class="pf-section-head">
            <GlassTabs
              :model-value="rightTab"
              :options="[
                { value: 'targets', label: '高杠杆靶点', badge: leverageCount },
                { value: 'dna', label: '错因基因 DNA' }
              ]"
              size="sm"
              @update:model-value="(v) => (rightTab = v as typeof rightTab)"
            />
            <button type="button" class="link-btn" @click="quizOpen = true">
              <PlayCircle :size="12" />靶向特训
            </button>
          </div>

          <div v-if="rightTab === 'targets'" class="pf-ledger-list">
            <div v-for="(t, i) in profile.leverageTargets" :key="t.kpCode" class="pf-ledger-row">
              <span class="pf-rank-chip num-tabular">0{{ i + 1 }}</span>
              <div class="pf-ledger-body">
                <div class="pf-ledger-meta">
                  <span class="pf-ledger-name">{{ t.kpName }}</span>
                  <span v-if="t.downstreamCount > 0" class="pf-unlock">
                    <GitBranch :size="11" />解锁 {{ t.downstreamCount }} 考点
                  </span>
                  <strong class="pf-ledger-pct num-tabular">{{ Math.round(t.mastery * 100) }}%</strong>
                </div>
                <div class="pf-bar-track">
                  <div
                    class="pf-bar-fill"
                    :class="{ 'is-weak': t.mastery < 0.55, 'is-mid': t.mastery >= 0.55 && t.mastery < 0.75 }"
                    :style="{ width: `${Math.round(t.mastery * 100)}%` }"
                  />
                </div>
              </div>
            </div>
            <div v-if="!profile.leverageTargets.length" class="empty-note">
              当前学科暂无高杠杆靶点数据，完成一次试卷归因后自动排序生成。
            </div>
          </div>

          <div v-else class="pf-ledger-list">
            <template v-if="profile.errorDna.length">
              <div v-for="e in profile.errorDna" :key="e.type" class="pf-ledger-row pf-ledger-row--dna">
                <div class="pf-ledger-body">
                  <div class="pf-ledger-meta">
                    <span class="pf-ledger-name">{{ e.type }}</span>
                    <strong class="pf-ledger-pct num-tabular">{{ e.count }} 题 · {{ e.ratio }}%</strong>
                  </div>
                  <div class="pf-bar-track">
                    <div class="pf-bar-fill is-dna" :style="{ width: `${Math.max(6, e.ratio)}%` }" />
                  </div>
                </div>
              </div>
            </template>
            <div v-else class="empty-note">当前学科视角暂无错题记录，表现非常稳健。</div>
          </div>
        </div>

        <!-- 右侧常驻斜切角批注单（AI 导师证据评语） -->
        <aside class="pf-col-notes" aria-label="AI 导师证据批注">
          <div class="pf-notes-head">
            <span class="pf-notes-kicker"><Sparkles :size="13" />AI 导师批注与复习节律</span>
          </div>

          <p v-if="profile.insight?.reviewRhythm" class="pf-rhythm">
            <b>建议节律</b>
            <span>{{ sanitizeProfileNarrative(profile.insight.reviewRhythm) }}</span>
          </p>

          <div v-if="profile.insight?.insights?.length" class="pf-notes-list">
            <article v-for="(item, idx) in profile.insight.insights" :key="idx" class="pf-note-item">
              <div class="pf-note-head">
                <strong>{{ sanitizeProfileNarrative(item.title) }}</strong>
                <span class="pf-note-ev num-tabular">{{ sanitizeProfileNarrative(item.evidence) }}</span>
              </div>
              <p>{{ sanitizeProfileNarrative(item.detail) }}</p>
            </article>
          </div>
          <div v-else-if="profile.aiInsights?.length" class="pf-notes-list">
            <article v-for="(tip, idx) in profile.aiInsights" :key="idx" class="pf-note-item">
              <p>{{ sanitizeProfileNarrative(tip) }}</p>
            </article>
          </div>
          <p v-else class="empty-note">完成一次试卷归因后，这里会自动生成带证据支撑的个性化诊断批注。</p>
        </aside>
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
  color: #38bdf8;
}
.c-teal {
  color: #2dd4bf;
}
.c-coral {
  color: #fda4af;
}

.pf-dossier {
  position: relative;
  min-width: 0;
  max-width: 100%;
  overflow-x: clip;
  box-sizing: border-box;
}

/* ============ 蒙版大气层：极坐标网 + 胶片噪点 ============ */
.pf-atmo {
  position: absolute;
  top: -8px;
  left: -12px;
  right: -12px;
  height: 490px;
  pointer-events: none;
  z-index: 0;
  overflow: hidden;
}

.pf-atmo__reticle {
  position: absolute;
  inset: 0;
  background-image:
    repeating-radial-gradient(
      circle at 74% 40%,
      rgba(148, 163, 184, 0.14) 0 1px,
      transparent 1px 64px
    ),
    linear-gradient(to right, transparent calc(74% - 0.5px), rgba(56, 189, 248, 0.14) 74%, transparent calc(74% + 0.5px)),
    linear-gradient(to bottom, transparent calc(40% - 0.5px), rgba(56, 189, 248, 0.12) 40%, transparent calc(40% + 0.5px));
  -webkit-mask-image: radial-gradient(ellipse 62% 76% at 74% 40%, #000 10%, transparent 72%);
  mask-image: radial-gradient(ellipse 62% 76% at 74% 40%, #000 10%, transparent 72%);
}

.pf-atmo__glow {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse 46% 58% at 74% 38%, rgba(56, 189, 248, 0.12), transparent 68%),
    radial-gradient(ellipse 38% 46% at 14% 18%, rgba(45, 212, 191, 0.08), transparent 66%);
  -webkit-mask-image: linear-gradient(to bottom, #000 45%, transparent 100%);
  mask-image: linear-gradient(to bottom, #000 45%, transparent 100%);
}

.pf-atmo__grain {
  position: absolute;
  inset: 0;
  opacity: 0.055;
  mix-blend-mode: overlay;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.88' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='1'/%3E%3C/svg%3E");
  -webkit-mask-image: linear-gradient(to bottom, #000 60%, transparent 100%);
  mask-image: linear-gradient(to bottom, #000 60%, transparent 100%);
}

@media (max-width: 768px) {
  .pf-atmo {
    display: none;
  }
}

.pf-mast,
.pf-spread,
.pf-campaign,
.pf-columns {
  position: relative;
  z-index: 1;
}

/* ============ 刊头 ============ */
.pf-mast {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  padding: 2px 0 18px;
}

.pf-mast__label {
  font-family: var(--font-mono);
  font-size: 11.5px;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

/* ============ 1. 无边界杂志跨页首屏 ============ */
.pf-spread {
  display: grid;
  grid-template-columns: minmax(0, 1.18fr) minmax(300px, 0.88fr);
  gap: 32px;
  align-items: center;
  padding: 12px 0 34px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.pf-spread__copy {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.pf-identity-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.pf-identity-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  font-weight: 600;
  color: #5eead4;
  letter-spacing: 0.04em;
}

.pf-headline {
  margin: 0;
  font-size: 38px;
  font-weight: 800;
  line-height: 1.12;
  letter-spacing: -0.035em;
  color: #f8fafc;
}

.pf-tagline {
  margin: 0;
  max-width: 56ch;
  font-size: 14px;
  line-height: 1.6;
  color: var(--ink-secondary);
}

.pf-quote {
  position: relative;
  margin: 4px 0 8px;
  padding: 4px 0 4px 16px;
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--ink-muted);
  max-width: 58ch;
}

.pf-quote::before {
  content: '';
  position: absolute;
  left: 0;
  top: 2px;
  bottom: 2px;
  width: 2px;
  background: linear-gradient(to bottom, #2dd4bf, #38bdf8, transparent);
}

.pf-quote__icon {
  color: #38bdf8;
  flex-shrink: 0;
  margin-top: 3px;
}

/* 开放式指标刻度（无外框 + conic-gradient 光学蒙版环） */
.pf-telemetry {
  display: grid;
  grid-template-columns: auto repeat(3, minmax(0, 1fr));
  gap: 20px;
  align-items: center;
  padding-top: 16px;
  border-top: 1px solid rgba(148, 163, 184, 0.12);
}

.pf-tele-ring {
  display: flex;
  align-items: center;
  gap: 12px;
  padding-right: 18px;
  border-right: 1px solid rgba(148, 163, 184, 0.12);
}

.pf-optical-ring {
  position: relative;
  width: 66px;
  height: 66px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.pf-optical-ring::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 50%;
  padding: 5px;
  background: conic-gradient(#2dd4bf 0%, #38bdf8 var(--pct, 60%), rgba(148, 163, 184, 0.14) var(--pct, 60%));
  -webkit-mask:
    linear-gradient(#000 0 0) content-box,
    linear-gradient(#000 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
}

.pf-optical-ring strong {
  font-size: 22px;
  font-weight: 800;
  letter-spacing: -0.04em;
  color: #f8fafc;
}

.pf-tele-copy,
.pf-tele-item {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.pf-tele-copy span,
.pf-tele-item span {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.pf-tele-item strong {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.08;
  letter-spacing: -0.03em;
  color: #f1f5f9;
}

.pf-tele-item small {
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-muted);
  margin-left: 2px;
}

.pf-tele-copy em,
.pf-tele-item em {
  font-style: normal;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.pf-tele-item em.is-alert {
  color: #fda4af;
}

/* 右侧无框悬浮五维雷达 */
.pf-spread__radar {
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 10px;
}

.pf-radar-stage {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 276px;
}

.pf-radar-halo {
  position: absolute;
  width: 246px;
  height: 246px;
  border-radius: 50%;
  background: conic-gradient(from 210deg, rgba(56, 189, 248, 0.2), transparent 36%, rgba(45, 212, 191, 0.16) 62%, transparent 88%);
  -webkit-mask-image: radial-gradient(circle, transparent 58%, #000 62%, #000 68%, transparent 72%);
  mask-image: radial-gradient(circle, transparent 58%, #000 62%, #000 68%, transparent 72%);
  pointer-events: none;
}

.pf-radar-canvas {
  position: relative;
  z-index: 1;
  width: 100%;
  height: 276px;
}

.pf-dim-strip {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
  padding-top: 10px;
  border-top: 1px solid rgba(148, 163, 184, 0.12);
}

.pf-dim-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  min-width: 0;
}

.pf-dim-item span {
  font-size: 11px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.pf-dim-item strong {
  font-size: 15px;
  font-weight: 700;
  color: #e2e8f0;
}

/* ============ 2. 7 日攻坚地铁轨道 ============ */
.pf-campaign {
  padding: 26px 0 30px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.pf-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 18px;
}

.pf-streak-readout {
  font-size: 12px;
  color: var(--ink-muted);
}

.pf-streak-readout b {
  color: #5eead4;
}

.pf-rail-wrap {
  position: relative;
  padding-top: 22px;
}

.pf-rail-track {
  position: absolute;
  top: 7px;
  left: 24px;
  right: 24px;
  height: 2px;
  background: rgba(148, 163, 184, 0.18);
  pointer-events: none;
}

.pf-rail-fill {
  height: 100%;
  background: linear-gradient(90deg, #2dd4bf, #38bdf8);
  box-shadow: 0 0 12px rgba(45, 212, 191, 0.55);
  transition: width 0.5s cubic-bezier(0.22, 1, 0.36, 1);
}

.pf-stations {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 10px;
}

.pf-station-slot {
  position: relative;
  display: flex;
  flex-direction: column;
}

.pf-station {
  position: relative;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 13px 12px 12px;
  border: none;
  background: rgba(17, 27, 41, 0.72);
  color: var(--ink-primary);
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  clip-path: polygon(0 0, calc(100% - 12px) 0, 100% 12px, 100% 100%, 0 100%);
  transition: background-color 0.16s ease, transform 0.16s ease;
}

.pf-station:hover {
  background: rgba(30, 46, 68, 0.85);
  transform: translateY(-2px);
}

.pf-station.is-done {
  background: linear-gradient(155deg, rgba(13, 148, 136, 0.28) 0%, rgba(15, 27, 42, 0.85) 100%);
}

.pf-station__node {
  position: absolute;
  top: -21px;
  left: 16px;
  z-index: 2;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: #0e1726;
  border: 2px solid rgba(148, 163, 184, 0.42);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #042f2e;
  cursor: pointer;
  transition: all 0.18s ease;
}

.pf-station-slot.is-done .pf-station__node {
  background: #2dd4bf;
  border-color: #2dd4bf;
  box-shadow: 0 0 12px rgba(45, 212, 191, 0.75);
}

.pf-station__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.pf-station__day {
  font-size: 11px;
  font-weight: 600;
  color: #7dd3fc;
}

.pf-station.is-done .pf-station__day {
  color: #5eead4;
}

.pf-station__min {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-subtle);
}

.pf-station__focus {
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.35;
  color: #f1f5f9;
}

.pf-station__action {
  margin: 0;
  font-size: 11px;
  line-height: 1.45;
  color: var(--ink-muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.pf-station__kp {
  margin-top: auto;
  padding-top: 6px;
  font-size: 11px;
  color: var(--ink-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.pf-open-slot :deep(.heatmap-card) {
  border: none;
  background: transparent;
  box-shadow: none;
  padding: 0;
}

/* ============ 3. 非对称编辑双栏 ============ */
.pf-columns {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  gap: 32px;
  align-items: start;
  padding-top: 26px;
}

.pf-col-ledger {
  min-width: 0;
}

.pf-ledger-list {
  display: flex;
  flex-direction: column;
}

.pf-ledger-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 13px 0;
  border-bottom: 1px solid rgba(148, 163, 184, 0.11);
}

.pf-ledger-row:last-child {
  border-bottom: none;
}

.pf-rank-chip {
  width: 28px;
  height: 24px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  color: #7dd3fc;
  background: rgba(56, 189, 248, 0.12);
  clip-path: polygon(0 0, calc(100% - 6px) 0, 100% 6px, 100% 100%, 0 100%);
}

.pf-ledger-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.pf-ledger-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.pf-ledger-name {
  font-weight: 600;
  color: #f1f5f9;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.pf-unlock {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 1px 7px;
  font-size: 11px;
  color: #7dd3fc;
  background: rgba(56, 189, 248, 0.1);
  flex-shrink: 0;
}

.pf-ledger-pct {
  margin-left: auto;
  font-size: 12.5px;
  color: var(--ink-secondary);
  flex-shrink: 0;
}

.pf-bar-track {
  height: 4px;
  background: rgba(148, 163, 184, 0.14);
  overflow: hidden;
}

.pf-bar-fill {
  height: 100%;
  background: #38bdf8;
  transition: width 0.55s cubic-bezier(0.22, 1, 0.36, 1);
}

.pf-bar-fill.is-weak {
  background: #f43f5e;
}

.pf-bar-fill.is-mid {
  background: #d4a24c;
}

.pf-bar-fill.is-dna {
  background: linear-gradient(90deg, #38bdf8, #2dd4bf);
}

/* 右侧常驻斜切角批注单 */
.pf-col-notes {
  position: relative;
  min-width: 0;
  padding: 20px 22px;
  background:
    linear-gradient(155deg, rgba(20, 32, 48, 0.88) 0%, rgba(10, 17, 28, 0.94) 100%);
  clip-path: polygon(0 0, calc(100% - 20px) 0, 100% 20px, 100% 100%, 0 100%);
  box-shadow: inset 0 1px 0 rgba(186, 230, 253, 0.12);
}

.pf-notes-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.pf-notes-kicker {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: #7dd3fc;
}

.pf-rhythm {
  margin: 0 0 14px;
  padding: 10px 12px;
  background: rgba(45, 212, 191, 0.08);
  font-size: 12px;
  line-height: 1.55;
  color: var(--ink-secondary);
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.pf-rhythm b {
  font-size: 11px;
  color: #5eead4;
}

.pf-notes-list {
  display: flex;
  flex-direction: column;
}

.pf-note-item {
  padding: 11px 0;
  border-top: 1px solid rgba(148, 163, 184, 0.11);
}

.pf-note-item:first-child {
  border-top: none;
  padding-top: 0;
}

.pf-note-head {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
  margin-bottom: 5px;
  min-width: 0;
}

.pf-note-head strong {
  font-size: 13px;
  font-weight: 600;
  color: #f1f5f9;
  line-height: 1.4;
}

.pf-note-ev {
  font-family: var(--font-mono);
  font-size: 11px;
  line-height: 1.45;
  color: #5eead4;
  word-break: break-word;
  max-width: 100%;
}

.pf-note-item p {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--ink-muted);
}

.link-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: none;
  background: transparent;
  color: #5faee3;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
}

.link-btn:hover {
  color: #f8fafc;
}

.empty-note {
  padding: 16px 0;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.matrix-table-wrap {
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.matrix-table {
  width: 100%;
  min-width: 560px;
  border-collapse: collapse;
  font-size: 12.5px;
}

.matrix-table th,
.matrix-table td {
  white-space: nowrap;
}

.matrix-table th {
  text-align: left;
  padding: 8px 10px 8px 0;
  font-size: 11.5px;
  color: var(--ink-subtle);
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.matrix-table td {
  padding: 10px 10px 10px 0;
  color: var(--ink-secondary);
  border-bottom: 1px solid rgba(148, 163, 184, 0.08);
}

.matrix-table tbody tr {
  cursor: pointer;
}

.matrix-table tbody tr:hover td,
.matrix-table tbody tr.active td {
  background: rgba(56, 189, 248, 0.07);
}

.mini-bar-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pf-kp-tag {
  font-size: 11.5px;
  padding: 2px 7px;
  background: rgba(148, 163, 184, 0.1);
  color: var(--ink-secondary);
}

/* ============ 响应式降级 ============ */
@media (max-width: 1180px) {
  .pf-spread {
    grid-template-columns: 1fr;
    gap: 24px;
  }
  .pf-columns {
    grid-template-columns: 1fr;
  }
  .pf-rail-wrap {
    padding-top: 0;
  }
  .pf-rail-track,
  .pf-station__node {
    display: none;
  }
  .pf-stations {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .pf-headline {
    font-size: 26px;
  }
  .pf-telemetry {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px;
  }
  .pf-tele-ring {
    padding-right: 0;
    border-right: none;
  }
  .pf-stations {
    grid-template-columns: 1fr;
  }
  .pf-dim-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .pf-mast__label {
    font-size: 11px;
  }
  .pf-col-notes {
    padding: 16px;
  }
  .pf-section-head :deep(.glass-tabs) {
    width: 100%;
  }
  .pf-section-head :deep(.glass-tabs__btn) {
    flex: 1 1 auto;
    justify-content: center;
    padding: 5px 6px;
    font-size: 11px;
    gap: 3px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .pf-rail-fill,
  .pf-bar-fill,
  .pf-station {
    transition: none !important;
  }
}
</style>
