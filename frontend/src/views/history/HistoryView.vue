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

const router = useRouter()
const subjectStore = useSubjectStore()
const loading = ref(true)
const tasks = ref<ParseTaskItem[]>([])
const statusFilter = ref<string>('ALL')
const keyword = ref('')
/* 台账加载失败时，列表会是空的 —— 不能让用户以为「没有试卷」，所以单独留一份失败态 */
const { error: loadError, capture: captureLoadError, clear: clearLoadError } = useLoadError('加载历史试卷失败')

const filtered = computed(() =>
  tasks.value.filter((t) => {
    const matchStatus = statusFilter.value === 'ALL' || t.status === statusFilter.value
    const q = keyword.value.trim().toLowerCase()
    // 学科名一并纳入搜索：文件名多半是 png/pdf，按「物理」「数学」搜不到会显得搜索失效
    const subjectName = (t.subjectName || subjectStore.getSubjectName(t.subject) || '').toLowerCase()
    const matchKw =
      !q ||
      t.fileName.toLowerCase().includes(q) ||
      t.taskNo.toLowerCase().includes(q) ||
      subjectName.includes(q) ||
      t.subject.toLowerCase().includes(q)
    return matchStatus && matchKw
  })
)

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

let tasksRequest: Promise<void> | null = null

function loadTasks(): Promise<void> {
  if (tasksRequest) return tasksRequest
  tasksRequest = (async () => {
    loading.value = true
    clearLoadError()
    try {
      tasks.value = await api.listTasks(undefined, subjectStore.activeSubject)
    } catch (err) {
      captureLoadError(err, '加载历史试卷失败')
      toast.error(err instanceof Error ? err.message : '加载历史试卷失败')
    } finally {
      loading.value = false
    }
  })().finally(() => {
    tasksRequest = null
  })
  return tasksRequest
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
  try {
    const md = await api.exportTaskMarkdown(t.id)
    triggerMarkdownDownload(`${t.taskNo}-${t.fileName.replace(/\.[^.]+$/, '')}.md`, md)
    toast.success('Markdown 笔记已导出')
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '导出失败')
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
  historyActive = false
  if (retryTimer) {
    window.clearTimeout(retryTimer)
    retryTimer = null
  }
})
</script>

<template>
  <div class="page-container is-fill" v-loading="loading">
    <header class="page-header">
      <div>
        <div class="page-header__eyebrow">试卷档案 · 笔记导出</div>
        <h1 class="page-header__title">历史试卷台账</h1>
        <p class="page-header__subtitle">
          全链路 traceId 追踪每次解析记录；支持 PARTIAL 免 OCR 续跑、打印级 PDF 报告与 Obsidian / Notion Markdown 一键导出。
        </p>
      </div>
      <div class="filters">
        <el-input v-model="keyword" placeholder="搜索试卷名、任务号或学科" clearable style="width: 220px" />
        <el-select v-model="statusFilter" style="width: 140px">
          <el-option label="全部状态" value="ALL" />
          <el-option label="已完成" value="SUCCEEDED" />
          <el-option label="部分完成" value="PARTIAL" />
          <el-option label="失败" value="FAILED" />
        </el-select>
      </div>
    </header>

    <div class="paper-card ledger-list num-tabular fill-grow">
      <div class="ledger-head">
        <span class="col-info">试卷与任务信息</span>
        <span class="col-meta">页码 / 题数</span>
        <span class="col-status">状态</span>
        <span class="col-ops">操作</span>
      </div>
      <div v-auto-animate class="ledger-body">
        <div v-for="t in filtered" :key="t.id" class="ledger-row">
          <div class="col-info">
            <div class="file-title">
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
            <span class="pill-badge" :class="statusMeta(t.status).cls">
              {{ statusMeta(t.status).label }} {{ t.progress }}%
            </span>
          </div>
          <div class="col-ops">
            <div class="ops-wrap">
              <button type="button" class="op-btn op-btn--primary" @click="router.push(`/task/${t.id}`)">
                <ExternalLink :size="12" />工作台
              </button>
              <button v-if="t.status === 'PARTIAL' || t.status === 'FAILED'" type="button" class="op-btn" @click="handleRetry(t)">
                <RefreshCw :size="12" />重试
              </button>
              <button type="button" class="op-btn" title="导出 Markdown" @click="handleExport(t)">
                <Download :size="12" />MD
              </button>
              <button type="button" class="op-btn" title="打印级 PDF 报告" @click="router.push(`/report/${t.id}`)">
                <Printer :size="12" />PDF
              </button>
              <button type="button" class="op-btn op-btn--danger" title="逻辑删除" @click="handleDelete(t)">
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

    <ExamComparisonCard />
  </div>
</template>

<style scoped>
.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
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
@media (max-width: 560px) {
  .filters {
    flex-direction: column;
    align-items: stretch;
  }
  .filters :deep(.el-input),
  .filters :deep(.el-select) {
    flex: 0 0 auto;
    width: 100% !important;
  }
}

.ledger-list {
  overflow: hidden;
}

.ledger-head {
  display: grid;
  grid-template-columns: minmax(220px, 1.8fr) 128px 118px auto;
  align-items: center;
  gap: 12px;
  padding: 11px 16px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-muted);
  background: var(--bg-surface-muted);
  border-bottom: 1px solid var(--border-hairline);
}

.ledger-head .col-ops {
  text-align: right;
}

.ledger-row {
  display: grid;
  grid-template-columns: minmax(220px, 1.8fr) 128px 118px auto;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border-hairline);
  transition: background-color 0.14s ease;
}

.ledger-row:last-child {
  border-bottom: none;
}

.ledger-row:hover {
  background: rgba(47, 148, 234, 0.08);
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
  display: inline-flex;
  justify-content: flex-end;
  align-items: center;
  gap: 4px;
  flex-wrap: nowrap;
}

.op-btn {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 4px 7px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-secondary);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}

.op-btn:hover {
  border-color: var(--border-strong);
  color: var(--ink-primary);
}

.op-btn--primary {
  background: var(--brand-indigo-soft);
  border-color: #C7D7E9;
  color: var(--brand-indigo);
}

.op-btn--danger:hover {
  border-color: var(--vermilion-border);
  background: var(--vermilion-soft);
  color: var(--vermilion);
}

.empty-cell {
  text-align: center;
  color: var(--ink-muted);
  padding: 40px !important;
}
</style>
