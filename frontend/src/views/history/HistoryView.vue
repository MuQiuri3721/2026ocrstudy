<script setup lang="ts">
import { computed, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import { toast } from 'vue-sonner'
import { Download, ExternalLink, Printer, RefreshCw, Trash2 } from 'lucide-vue-next'
import { api } from '@/api/client'
import LoadErrorState from '@/components/LoadErrorState.vue'
import { useLoadError } from '@/composables/useLoadError'
import type { ParseTaskItem, TaskStatus } from '@/types/domain'
import { triggerMarkdownDownload } from '@/utils/markdownExport'
import ExamComparisonCard from '@/components/ExamComparisonCard.vue'
import StackedMetadataTags, { type MetadataTagItem } from '@/components/motion/StackedMetadataTags.vue'
import { useSubjectStore } from '@/stores/subject'
import { createScopedRequest } from '@/utils/scopedRequest'

const router = useRouter()
const subjectStore = useSubjectStore()
const loading = ref(true)
const exportingId = ref<number | null>(null)
const tasks = ref<ParseTaskItem[]>([])
const statusFilter = ref<string>('ALL')
const keyword = ref('')
/* 台账加载失败时，列表会是空的 —— 不能让用户以为「没有试卷」，所以单独留一份失败态 */
const { error: loadError, capture: captureLoadError, clear: clearLoadError } = useLoadError('加载历史试卷失败')

const filtered = computed(() =>
  tasks.value.filter((t) => {
    const matchStatus = statusFilter.value === 'ALL' || t.status === statusFilter.value
    const q = keyword.value.trim().toLowerCase()
    const qCompact = q.replace(/[\s#-]/g, '')
    // 学科名、任务号、任务 ID、文件名全部纳入检索
    const subjectName = (t.subjectName || subjectStore.getSubjectName(t.subject) || '').toLowerCase()
    const fileName = (t.fileName || '').toLowerCase()
    const taskNo = (t.taskNo || '').toLowerCase()
    const taskNoCompact = taskNo.replace(/[\s#-]/g, '')
    const taskIdStr = String(t.id ?? '')
    const subjectCode = (t.subject || '').toLowerCase()
    const matchKw =
      !q ||
      fileName.includes(q) ||
      taskNo.includes(q) ||
      (qCompact.length > 0 && taskNoCompact.includes(qCompact)) ||
      taskIdStr === qCompact ||
      subjectName.includes(q) ||
      subjectCode.includes(q)
    return matchStatus && matchKw
  })
)

const isFiltered = computed(() => Boolean(keyword.value.trim()) || statusFilter.value !== 'ALL')

const selectedSubject = computed({
  get: () => subjectStore.activeSubject,
  set: (val: string) => subjectStore.setActiveSubject(val || 'all')
})

const archiveStats = computed(() => {
  const total = tasks.value.length
  const doneCount = tasks.value.filter((t) => t.status === 'SUCCEEDED').length
  const totalQuestions = tasks.value.reduce((acc, t) => acc + (t.questionCount ?? 0), 0)
  const totalWrong = tasks.value.reduce((acc, t) => acc + (t.wrongCount ?? 0), 0)
  return { total, doneCount, totalQuestions, totalWrong }
})

function statusMeta(st: TaskStatus): { label: string; cls: string } {
  if (st === 'SUCCEEDED') return { label: '已完成', cls: 'pill-badge--jade' }
  if (st === 'PARTIAL') return { label: '部分完成', cls: 'pill-badge--amber' }
  if (st === 'FAILED') return { label: '失败', cls: 'pill-badge--vermilion' }
  return { label: st, cls: 'pill-badge--indigo' }
}

function rowTags(t: ParseTaskItem): MetadataTagItem[] {
  const list: MetadataTagItem[] = [
    { label: t.subjectName || subjectStore.getSubjectName(t.subject), tone: 'blue' },
    { label: `P${t.pageRange}`, tone: 'muted' }
  ]
  if (t.wrongCount != null && t.wrongCount > 0) {
    list.push({ label: `${t.wrongCount} 错题`, tone: 'coral' })
  } else if (t.questionCount != null) {
    list.push({ label: `${t.questionCount} 题`, tone: 'teal' })
  }
  return list
}

let retryTimer: number | null = null

const tasksRequest = createScopedRequest(() => subjectStore.activeSubject)

function loadTasks(): Promise<void> {
  return tasksRequest.run(async (subject, isCurrent) => {
    loading.value = true
    clearLoadError()
    try {
      const next = await api.listTasks(undefined, subject)
      if (isCurrent()) tasks.value = next
    } catch (err) {
      if (!isCurrent()) return
      captureLoadError(err, '加载历史试卷失败')
      toast.error(err instanceof Error ? err.message : '加载历史试卷失败')
    } finally {
      if (isCurrent()) loading.value = false
    }
  })
}

async function handleRetry(t: ParseTaskItem) {
  try {
    await api.retryTask(t.id)
    toast.success(`任务 ${t.taskNo} 已触发重试（PARTIAL 跳过 OCR 仅重跑生成）`)
    if (retryTimer) window.clearTimeout(retryTimer)
    retryTimer = window.setTimeout(() => void loadTasks(), 1900)
    await loadTasks()
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '重试失败')
  }
}

async function handleExport(t: ParseTaskItem) {
  if (exportingId.value === t.id) return
  exportingId.value = t.id
  try {
    const md = await api.exportTaskMarkdown(t.id)
    triggerMarkdownDownload(`${t.taskNo}-${t.fileName.replace(/\.[^.]+$/, '')}.md`, md)
    toast.success(`已导出 ${t.taskNo} Markdown 笔记`)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '导出失败')
  } finally {
    exportingId.value = null
  }
}

async function handleDelete(t: ParseTaskItem) {
  try {
    await ElMessageBox.confirm(`确认逻辑删除任务「${t.fileName}」？删除后将从台账隐藏。`, '逻辑删除确认', {
      type: 'warning',
      confirmButtonText: '确认删除',
      cancelButtonText: '取消'
    })
  } catch {
    return // 用户取消
  }
  try {
    await api.deleteTask(t.id)
    toast.success('任务已逻辑删除')
    await loadTasks()
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '删除任务失败')
  }
}

let historyActive = true

watch(() => subjectStore.activeSubject, () => {
  tasks.value = []
  if (historyActive) void loadTasks()
})

onMounted(() => {
  historyActive = true
  void loadTasks()
})

onActivated(() => {
  historyActive = true
  void loadTasks()
})

onDeactivated(() => {
  historyActive = false
  if (retryTimer) {
    window.clearTimeout(retryTimer)
    retryTimer = null
  }
})

onBeforeUnmount(() => {
  tasksRequest.invalidate()
  historyActive = false
  if (retryTimer) {
    window.clearTimeout(retryTimer)
    retryTimer = null
  }
})
</script>

<template>
  <div class="page-container is-fill history-page" v-loading="loading">
    <div class="hx-atmo" aria-hidden="true" />
    <header class="page-header hx-masthead">
      <div>
        <div class="page-header__eyebrow hx-eyebrow">试卷档案 · 全学科解析台账</div>
        <h1 class="page-header__title hx-title">历史试卷台账</h1>
        <p class="page-header__subtitle hx-subtitle">
          完整记录每次试卷解析与归因档案；支持部分完成任务免重识续跑、打印级 PDF 报告与双链笔记一键导出。
        </p>
      </div>
      <div class="filters">
        <el-select
          v-model="selectedSubject"
          size="default"
          style="width: 156px"
          placeholder="筛选学科"
          aria-label="按学科筛选历史试卷"
        >
          <el-option label="全部学科" value="all" />
          <el-option
            v-for="pack in subjectStore.packs"
            :key="pack.code"
            :label="pack.name"
            :value="pack.code"
          />
        </el-select>
        <el-input v-model="keyword" placeholder="搜索试卷名、任务号或学科" clearable style="width: 220px" />
        <span v-if="isFiltered" class="filter-hit-pill num-tabular">命中 {{ filtered.length }} / {{ tasks.length }} 卷</span>
        <div class="status-pills" role="group" aria-label="任务状态筛选">
          <button
            v-for="opt in [
              { label: '全部状态', value: 'ALL' },
              { label: '已完成', value: 'SUCCEEDED' },
              { label: '部分完成', value: 'PARTIAL' },
              { label: '失败', value: 'FAILED' }
            ]"
            :key="opt.value"
            type="button"
            class="status-pill"
            :class="{ active: statusFilter === opt.value }"
            @click="statusFilter = opt.value"
          >
            {{ opt.label }}
          </button>
        </div>
      </div>
    </header>

    <section class="hx-summary-strip num-tabular" aria-label="档案总览统计">
      <div class="hx-stat">
        <span class="hx-stat__label">归档卷数</span>
        <strong class="hx-stat__val">{{ archiveStats.total }}<em class="hx-stat__unit">卷</em></strong>
      </div>
      <div class="hx-stat">
        <span class="hx-stat__label">已完成分析</span>
        <strong class="hx-stat__val hx-stat__val--jade">{{ archiveStats.doneCount }}<em class="hx-stat__unit">卷</em></strong>
      </div>
      <div class="hx-stat">
        <span class="hx-stat__label">累计识别题数</span>
        <strong class="hx-stat__val">{{ archiveStats.totalQuestions }}<em class="hx-stat__unit">题</em></strong>
      </div>
      <div class="hx-stat">
        <span class="hx-stat__label">累计归因错题</span>
        <strong class="hx-stat__val hx-stat__val--coral">{{ archiveStats.totalWrong }}<em class="hx-stat__unit">题</em></strong>
      </div>
    </section>

    <div class="ledger-list num-tabular fill-grow">
      <div class="ledger-head">
        <span class="col-info">试卷与任务信息</span>
        <span class="col-meta">页码 / 题数</span>
        <span class="col-status">状态</span>
        <span class="col-ops">操作</span>
      </div>
      <div v-auto-animate class="ledger-body">
        <div v-for="(t, rowIdx) in filtered" :key="t.id" class="ledger-row">
          <div class="col-info">
            <div class="file-title">
              <span class="hx-row-index">{{ String(rowIdx + 1).padStart(2, '0') }}</span>
              <span class="file-title__name" :title="t.fileName">{{ t.fileName }}</span>
              <StackedMetadataTags :tags="rowTags(t)" />
            </div>
            <div class="file-sub">{{ t.taskNo }} · {{ t.createdAt }}</div>
            <div v-if="t.errorMsg" class="err-hint">{{ t.errorMsg }}</div>
          </div>
          <div class="col-meta">
            <div class="meta-main">第 {{ t.pageRange }} 页</div>
            <div class="file-sub">共 {{ t.questionCount ?? '-' }} 题 · 错 {{ t.wrongCount ?? '-' }} 题</div>
          </div>
          <div class="col-status">
            <span class="pill-badge hx-status-chamfer" :class="statusMeta(t.status).cls">
              {{ statusMeta(t.status).label }} {{ t.progress }}%
            </span>
          </div>
          <div class="col-ops">
            <div class="ops-wrap">
              <button type="button" class="op-btn op-btn--primary" @click="router.push(`/task/${t.id}`)">
                <ExternalLink :size="12" />工作台
              </button>
              <button v-if="t.status === 'PARTIAL' || t.status === 'FAILED'" type="button" class="op-btn op-btn--ghost" @click="handleRetry(t)">
                <RefreshCw :size="12" />重试
              </button>
              <button
                type="button"
                class="op-btn op-btn--ghost"
                title="导出 Markdown"
                :disabled="exportingId === t.id"
                @click="handleExport(t)"
              >
                <Download :size="12" />{{ exportingId === t.id ? '导出中' : 'MD' }}
              </button>
              <button type="button" class="op-btn op-btn--ghost" title="打印级 PDF 报告" @click="router.push(`/report/${t.id}`)">
                <Printer :size="12" />PDF
              </button>
              <button type="button" class="op-btn op-btn--ghost op-btn--danger" title="逻辑删除" @click="handleDelete(t)">
                <Trash2 :size="12" />
              </button>
            </div>
          </div>
        </div>
        <div v-if="loadError" class="empty-cell">
          <LoadErrorState :message="loadError" title="历史台账没能加载出来" @retry="loadTasks()" />
        </div>
        <div v-else-if="!filtered.length" class="empty-cell">暂无匹配的试卷解析任务</div>
      </div>
    </div>

    <section class="hx-comparison-band">
      <ExamComparisonCard :keyword="keyword" />
    </section>
  </div>
</template>

<style scoped>
/* ── 档案索引氛围层：左上角纸面光晕 + 胶片微粒 ── */
.history-page {
  position: relative;
  isolation: isolate;
}

.history-page > :not(.hx-atmo) {
  position: relative;
  z-index: 1;
}

.hx-atmo {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  overflow: hidden;
}

.hx-atmo::before {
  content: '';
  position: absolute;
  inset: 0;
  background:
    radial-gradient(58% 46% at 14% 0%, rgba(148, 163, 184, 0.11) 0%, rgba(56, 189, 248, 0.05) 40%, transparent 72%),
    radial-gradient(40% 35% at 88% 4%, rgba(45, 212, 191, 0.05) 0%, transparent 65%);
  -webkit-mask-image: linear-gradient(to bottom, #000 0%, transparent 100%);
  mask-image: linear-gradient(to bottom, #000 0%, transparent 100%);
}

.hx-atmo::after {
  content: '';
  position: absolute;
  inset: 0;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
  mix-blend-mode: overlay;
  opacity: 0.038;
}

.hx-masthead {
  background: transparent;
  border: none;
  border-radius: 0;
  box-shadow: none;
  padding: 6px 0 16px;
  margin-bottom: 0;
}

.hx-eyebrow {
  letter-spacing: 0.12em;
  color: rgba(148, 163, 184, 0.85);
}

.hx-title {
  letter-spacing: -0.02em;
}

.hx-subtitle {
  max-width: 640px;
}

.filter-hit-pill {
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid rgba(56, 189, 248, 0.35);
  background: rgba(56, 189, 248, 0.1);
  color: #7dd3fc;
  font-size: 11.5px;
  white-space: nowrap;
}

.hx-summary-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  border-top: 1px solid rgba(148, 163, 184, 0.2);
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
  margin-bottom: 18px;
}

.hx-stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px 20px 14px 0;
  border-right: 1px solid rgba(148, 163, 184, 0.12);
}

.hx-stat + .hx-stat {
  padding-left: 20px;
}

.hx-stat:last-child {
  border-right: none;
}

.hx-stat__label {
  font-size: 11.5px;
  letter-spacing: 0.04em;
  color: var(--ink-subtle);
}

.hx-stat__val {
  font-size: 26px;
  font-weight: 700;
  line-height: 1.05;
  color: #f1f5f9;
}

.hx-stat__val--jade {
  color: #5eead4;
}

.hx-stat__val--coral {
  color: #fb7185;
}

.hx-stat__unit {
  font-style: normal;
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-muted);
  margin-left: 4px;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.status-pills {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 0;
  border-radius: 0;
  border: none;
  border-bottom: 1px solid rgba(148, 163, 184, 0.16);
  background: transparent;
  flex-wrap: wrap;
}

.status-pill {
  border: none;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--ink-muted);
  font-size: 12px;
  font-weight: 500;
  padding: 6px 10px;
  border-radius: 0;
  margin-bottom: -1px;
  cursor: pointer;
  transition: color 0.15s ease, border-color 0.15s ease;
}

.status-pill:hover {
  color: var(--ink-primary);
}

.status-pill.active {
  background: transparent;
  border-bottom-color: #38bdf8;
  color: #e0f2fe;
  font-weight: 600;
}

@media (max-width: 900px) {
  .filters {
    width: 100%;
  }
  .filters :deep(.el-input),
  .filters :deep(.el-select) {
    flex: 1 1 140px;
    width: auto !important;
    max-width: 100%;
  }
}

/* 手机竖屏：两个筛选控件并排时各只剩约 178px，
   搜索框放不下「搜索试卷名、任务号或学科」而把 placeholder 裁掉，改为上下排列 */
@media (max-width: 640px) {
  .hx-masthead {
    padding: 4px 0 12px;
  }
  .page-header > div:first-child {
    display: none;
  }
  .hx-summary-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .hx-stat {
    padding: 10px 12px 10px 0;
  }
  .hx-stat:nth-child(2n) {
    border-right: none;
    padding-left: 12px;
  }
  .hx-stat:nth-child(2n + 1) {
    padding-left: 0;
  }
  .hx-stat:nth-child(-n + 2) {
    border-bottom: 1px solid rgba(148, 163, 184, 0.12);
  }
  .hx-stat__val {
    font-size: 21px;
  }
  .filters {
    flex-direction: column;
    align-items: stretch;
  }
  .filters :deep(.el-input),
  .filters :deep(.el-select) {
    flex: 0 0 auto;
    width: 100% !important;
  }
  .ops-wrap {
    flex-wrap: wrap !important;
  }
}

.ledger-list {
  overflow: visible;
  background: transparent;
  border: none;
  box-shadow: none;
}

.ledger-head {
  display: grid;
  grid-template-columns: minmax(220px, 1fr) 132px 118px 304px;
  align-items: center;
  gap: 14px;
  padding: 10px 12px;
  font-size: 11px;
  letter-spacing: 0.06em;
  font-weight: 600;
  color: var(--ink-subtle);
  background: transparent;
  border-bottom: 1px solid rgba(148, 163, 184, 0.22);
}

.ledger-head .col-ops {
  text-align: right;
}

.ledger-row {
  display: grid;
  grid-template-columns: minmax(220px, 1fr) 132px 118px 304px;
  align-items: center;
  gap: 14px;
  padding: 16px 12px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.12);
  transition: background-color 0.15s ease;
}

.ledger-row:last-child {
  border-bottom: none;
}

.ledger-row:hover {
  background: rgba(56, 189, 248, 0.05);
}

.hx-row-index {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: rgba(148, 163, 184, 0.52);
  margin-right: 4px;
}

.hx-status-chamfer {
  border-radius: 0;
  padding: 3px 12px;
  clip-path: polygon(6px 0, 100% 0, calc(100% - 6px) 100%, 0 100%);
}

.col-info,
.col-meta,
.col-status,
.col-ops {
  min-width: 0;
}

.meta-main {
  font-size: 13px;
  font-weight: 500;
  color: var(--ink-primary);
}

.ops-wrap {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
}

@media (max-width: 1120px) {
  .ledger-head {
    display: none;
  }
  .ledger-row {
    grid-template-columns: 1fr auto;
    gap: 8px 14px;
  }
  .col-info {
    grid-column: 1 / -1;
  }
  .col-meta {
    display: flex;
    align-items: baseline;
    gap: 10px;
  }
  .col-ops {
    grid-column: 1 / -1;
  }
  .ops-wrap {
    justify-content: flex-start;
  }
}

.file-title {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-weight: 600;
  color: var(--ink-primary);
  font-size: 13.5px;
  line-height: 1.4;
}

.file-title__name {
  word-break: break-word;
}

.file-sub {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-muted);
  margin-top: 2px;
}

.err-hint {
  margin-top: 4px;
  font-size: 12px;
  color: var(--amber);
}

.nowrap-cell {
  white-space: nowrap;
}

.ops-cell {
  white-space: nowrap;
  text-align: right;
}

.ops-wrap {
  display: flex;
  width: 100%;
  justify-content: flex-end;
  align-items: center;
  gap: 5px;
  flex-wrap: nowrap;
}

.op-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 9px;
  border-radius: 4px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--ink-muted);
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
  cursor: pointer;
  transition: color 0.15s ease, background-color 0.15s ease, border-color 0.15s ease;
}

.op-btn:hover {
  color: var(--ink-primary);
  background: rgba(148, 163, 184, 0.1);
}

.op-btn--primary {
  background: rgba(56, 189, 248, 0.14);
  border-color: rgba(56, 189, 248, 0.36);
  color: #bae6fd;
  padding: 5px 11px;
}

.op-btn--primary:hover {
  background: rgba(56, 189, 248, 0.24);
  border-color: rgba(56, 189, 248, 0.62);
  color: #f0f9ff;
}

.op-btn--ghost {
  color: rgba(148, 163, 184, 0.8);
}

.op-btn--danger:hover {
  border-color: var(--vermilion-border);
  background: var(--vermilion-soft);
  color: var(--vermilion);
}

.hx-comparison-band {
  margin-top: 22px;
  padding-top: 20px;
  border-top: 1px solid rgba(148, 163, 184, 0.16);
}

.hx-comparison-band :deep(.paper-card) {
  background: transparent;
  border: none;
  box-shadow: none;
  padding-left: 0;
  padding-right: 0;
}

.empty-cell {
  text-align: center;
  color: var(--ink-muted);
  padding: 40px !important;
}
</style>
