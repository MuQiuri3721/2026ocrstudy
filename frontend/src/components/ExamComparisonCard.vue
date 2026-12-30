<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { api } from '@/api/client'
import type { ExamComparisonResponse } from '@/types/domain'
import { useSubjectStore } from '@/stores/subject'

const props = defineProps<{
  keyword?: string
}>()

const subjectStore = useSubjectStore()
const loading = ref(true)
const data = ref<ExamComparisonResponse | null>(null)
const error = ref('')

const hasData = computed(() => (data.value?.examCount ?? 0) > 0)
const growthVelocityLabel = computed(() => {
  const v = data.value?.summary.growthVelocity
  if (typeof v === 'string') return v
  if (typeof v === 'number') {
    const pct = Math.round(v * 1000) / 10
    if (pct >= 3) return `稳步上升（+${pct}%/卷）`
    if (pct > 0) return `小幅提升（+${pct}%/卷）`
    if (pct < 0) return `阶段回落（${pct}%/卷）`
    return '平台攻坚期'
  }
  return '平台攻坚期'
})
const exams = computed(() => {
  const list = data.value?.exams ?? []
  const q = (props.keyword || '').trim().toLowerCase()
  if (!q) return list
  return list.filter(
    (e) =>
      e.title.toLowerCase().includes(q) ||
      e.taskNo.toLowerCase().includes(q) ||
      e.subjectName.toLowerCase().includes(q) ||
      e.subject.toLowerCase().includes(q)
  )
})

function formatPctPoints(v: number | undefined | null): string {
  if (v === undefined || v === null || Number.isNaN(v)) return '—'
  return `${Math.round(v)}%`
}

function formatRatioPct(v: number | undefined | null): string {
  if (v === undefined || v === null || Number.isNaN(v)) return '—'
  return `${Math.round(v * 100)}%`
}

function formatAccuracy(exam: ExamComparisonResponse['exams'][number]): string {
  if (!exam.questionCount || exam.questionCount <= 0) return '—'
  if (exam.gradedCount === 0) return '未批改'
  return formatPctPoints(exam.accuracyRate)
}

function deltaPctPoints(v: number | undefined | null): string {
  if (v === undefined || v === null || Number.isNaN(v)) return '—'
  const sign = v > 0 ? '+' : ''
  return `${sign}${v.toFixed(1)}%`
}

function deltaRatioPct(v: number | undefined | null): string {
  if (v === undefined || v === null || Number.isNaN(v)) return '—'
  const sign = v > 0 ? '+' : ''
  return `${sign}${(v * 100).toFixed(1)}%`
}

let pollTimer: number | null = null
let pollAttempts = 0
let disposed = false

function clearPoll() {
  if (pollTimer !== null) {
    window.clearTimeout(pollTimer)
    pollTimer = null
  }
}

async function refreshCoachOnly() {
  const reqSubject = subjectStore.activeSubject
  try {
    const next = await api.getExamComparison(reqSubject)
    if (disposed || subjectStore.activeSubject !== reqSubject) return
    data.value = next
    if (next?.coachPending && pollAttempts < 5) {
      pollAttempts += 1
      pollTimer = window.setTimeout(() => { void refreshCoachOnly() }, 2500)
    }
  } catch {
    // 后台刷新失败保留当前数据
  }
}

async function load() {
  clearPoll()
  pollAttempts = 0
  loading.value = true
  error.value = ''
  const reqSubject = subjectStore.activeSubject
  try {
    const next = await api.getExamComparison(reqSubject)
    if (disposed || subjectStore.activeSubject !== reqSubject) return
    data.value = next
    if (data.value?.coachPending) {
      pollTimer = window.setTimeout(() => { void refreshCoachOnly() }, 2500)
    }
  } catch (e) {
    if (!disposed && subjectStore.activeSubject === reqSubject) {
      error.value = e instanceof Error ? e.message : '成长对比加载失败'
    }
  } finally {
    if (!disposed && subjectStore.activeSubject === reqSubject) {
      loading.value = false
    }
  }
}

onMounted(load)
watch(() => subjectStore.activeSubject, load)
onBeforeUnmount(() => {
  disposed = true
  clearPoll()
})
</script>

<template>
  <section class="paper-card panel-card exam-compare" v-loading="loading">
    <div class="panel-head">
      <div>
        <h3 class="panel-title">多卷成长对比</h3>
        <p class="panel-desc">同一学科下每次试卷的掌握度、正确率与错因结构横向对比，并给出考前冲刺建议</p>
      </div>
      <span v-if="data" class="field-caption num-tabular">共 {{ data.examCount }} 份 · {{ growthVelocityLabel }}</span>
    </div>

    <p v-if="error" class="field-caption">{{ error }}</p>
    <p v-else-if="!loading && !hasData" class="field-caption">当前学科还没有可对比的试卷，先上传一份试试。</p>

    <div v-else-if="hasData" class="compare-body">
      <div class="compare-summary">
        <div class="sum-item">
          <span class="sum-label">正确率变化</span>
          <strong class="sum-value" :class="{ up: data!.summary.accuracyDelta >= 0, down: data!.summary.accuracyDelta < 0 }">
            {{ deltaPctPoints(data!.summary.accuracyDelta) }}
          </strong>
        </div>
        <div class="sum-item">
          <span class="sum-label">平均掌握度变化</span>
          <strong class="sum-value" :class="{ up: data!.summary.avgMasteryDelta >= 0, down: data!.summary.avgMasteryDelta < 0 }">
            {{ deltaRatioPct(data!.summary.avgMasteryDelta) }}
          </strong>
        </div>
        <div class="sum-item">
          <span class="sum-label">已攻克知识点</span>
          <strong class="sum-value">{{ data!.summary.conqueredCount }}</strong>
        </div>
        <div class="sum-item">
          <span class="sum-label">反复薄弱知识点</span>
          <strong class="sum-value down">{{ data!.summary.recurringWeakCount }}</strong>
        </div>
      </div>

      <div class="table-wrap">
        <table class="compare-table num-tabular">
          <thead>
            <tr>
              <th>试卷</th>
              <th>日期</th>
              <th>题量</th>
              <th>正确率</th>
              <th>平均掌握度</th>
              <th>较上一卷</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="exam in exams" :key="exam.taskId">
              <td class="exam-title">{{ exam.title }}</td>
              <td>{{ exam.createdAt?.slice(0, 10) }}</td>
              <td>{{ exam.questionCount }} 题</td>
              <td>{{ formatAccuracy(exam) }}</td>
              <td>
                <div class="mini-bar-cell">
                  <div class="bar-track" style="max-width: 90px">
                    <div class="bar-fill" :style="{ width: `${Math.round(exam.avgMastery * 100)}%` }"></div>
                  </div>
                  <span>{{ formatRatioPct(exam.avgMastery) }}</span>
                </div>
              </td>
              <td :class="exam.masteryDeltaFromPrev >= 0 ? 'up' : 'down'">{{ deltaRatioPct(exam.masteryDeltaFromPrev) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="data!.conqueredKps.length || data!.recurringWeakKps.length" class="kp-split">
        <div v-if="data!.conqueredKps.length" class="kp-group">
          <h4>已攻克</h4>
          <span v-for="kp in data!.conqueredKps" :key="kp.kpCode" class="kp-chip">
            {{ kp.kpName }} +{{ Math.round(kp.gain * 100) }}%
          </span>
        </div>
        <div v-if="data!.recurringWeakKps.length" class="kp-group">
          <h4>反复薄弱</h4>
          <span v-for="kp in data!.recurringWeakKps" :key="kp.kpCode" class="kp-chip kp-chip--warn">
            {{ kp.kpName }} ×{{ kp.appearances }}
          </span>
        </div>
      </div>

      <div v-if="data!.coachReport" class="coach-box">
        <h4>{{ data!.coachReport.headline }}</h4>
        <p class="field-caption">预期提升 {{ data!.coachReport.predictedGainRange }} · {{ data!.summary.focusRecommendation }}</p>
        <ul v-if="data!.coachReport.examDayChecklist.length" class="coach-list">
          <li v-for="(item, idx) in data!.coachReport.examDayChecklist" :key="idx">{{ item }}</li>
        </ul>
      </div>
    </div>
  </section>
</template>

<style scoped>
.exam-compare { width: 100%; min-width: 0; max-width: 100%; box-sizing: border-box; overflow: hidden; }
.compare-body { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.compare-summary { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.sum-item { background: var(--el-fill-color-lighter); border-radius: 8px; padding: 10px 12px; display: flex; flex-direction: column; gap: 4px; }
.sum-label { font-size: 12px; color: var(--el-text-color-secondary); }
.sum-value { font-size: 20px; }
.sum-value.up, .up { color: var(--jade); }
.sum-value.down, .down { color: var(--vermilion); }
.table-wrap {
  width: 100%;
  max-width: 100%;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  padding-right: 12px;
  mask-image: linear-gradient(to right, #000 94%, transparent 100%);
  -webkit-mask-image: linear-gradient(to right, #000 94%, transparent 100%);
}
@media (min-width: 769px) {
  .table-wrap {
    padding-right: 0;
    mask-image: none;
    -webkit-mask-image: none;
  }
}
.compare-table { width: 100%; min-width: 520px; border-collapse: collapse; font-size: 13px; }
.compare-table th, .compare-table td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--el-border-color-lighter); white-space: nowrap; }
.compare-table th { font-weight: 600; color: var(--el-text-color-secondary); font-size: 12px; }
.exam-title { max-width: 260px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mini-bar-cell { display: flex; align-items: center; gap: 8px; }
.bar-track { flex: 1; height: 6px; background: var(--el-fill-color); border-radius: 3px; overflow: hidden; }
.bar-fill { height: 100%; background: #38bdf8; }
.kp-split { display: flex; flex-wrap: wrap; gap: 18px; }
.kp-group { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.kp-group h4 { font-size: 12px; color: var(--el-text-color-secondary); margin: 0 4px 0 0; font-weight: 600; }
.kp-chip--warn { background: var(--vermilion-soft); color: var(--vermilion); }
.coach-box { border-left: 3px solid var(--jade); padding: 8px 0 8px 12px; }
.coach-box h4 { margin: 0 0 4px; font-size: 14px; }
.coach-list { margin: 8px 0 0; padding-left: 18px; font-size: 12px; color: var(--el-text-color-regular); }
@media (max-width: 768px) {
  .compare-summary { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
