<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Download, ExternalLink, Printer, RefreshCw, Trash2 } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { ParseTaskItem, TaskStatus } from '@/types/domain'
import { triggerMarkdownDownload } from '@/utils/markdownExport'
import { useSubjectStore } from '@/stores/subject'

const router = useRouter()
const subjectStore = useSubjectStore()
const loading = ref(true)
const tasks = ref<ParseTaskItem[]>([])
const statusFilter = ref<string>('ALL')
const keyword = ref('')

const filtered = computed(() =>
  tasks.value.filter((t) => {
    const matchStatus = statusFilter.value === 'ALL' || t.status === statusFilter.value
    const q = keyword.value.trim().toLowerCase()
    const matchKw = !q || t.fileName.toLowerCase().includes(q) || t.taskNo.toLowerCase().includes(q)
    return matchStatus && matchKw
  })
)

function statusMeta(st: TaskStatus): { label: string; cls: string } {
  if (st === 'SUCCEEDED') return { label: '已完成', cls: 'pill-badge--jade' }
  if (st === 'PARTIAL') return { label: '部分完成', cls: 'pill-badge--amber' }
  if (st === 'FAILED') return { label: '失败', cls: 'pill-badge--vermilion' }
  return { label: st, cls: 'pill-badge--indigo' }
}

async function loadTasks() {
  loading.value = true
  try {
    tasks.value = await api.listTasks(undefined, subjectStore.activeSubject)
  } finally {
    loading.value = false
  }
}

async function handleRetry(t: ParseTaskItem) {
  try {
    await api.retryTask(t.id)
    ElMessage.success(`任务 ${t.taskNo} 已触发重试（PARTIAL 跳过 OCR 仅重跑生成）`)
    window.setTimeout(loadTasks, 1900)
    await loadTasks()
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '重试失败')
  }
}

async function handleExport(t: ParseTaskItem) {
  try {
    const md = await api.exportTaskMarkdown(t.id)
    triggerMarkdownDownload(`${t.taskNo}-${t.fileName.replace(/\.[^.]+$/, '')}.md`, md)
    ElMessage.success('Markdown 笔记已导出')
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '导出失败')
  }
}

async function handleDelete(t: ParseTaskItem) {
  try {
    await ElMessageBox.confirm(`确认逻辑删除任务「${t.fileName}」？删除后将从台账隐藏。`, '逻辑删除确认', {
      type: 'warning',
      confirmButtonText: '确认删除',
      cancelButtonText: '取消'
    })
    await api.deleteTask(t.id)
    ElMessage.success('任务已逻辑删除')
    await loadTasks()
  } catch {
    // cancelled
  }
}

onMounted(loadTasks)
</script>

<template>
  <div class="page-container" v-loading="loading">
    <header class="page-header">
      <div>
        <div class="page-header__eyebrow">TASK ARCHIVE &amp; MARKDOWN EXPORT</div>
        <h1 class="page-header__title">历史试卷台账</h1>
        <p class="page-header__subtitle">
          全链路 traceId 追踪每次解析记录；支持 PARTIAL 免 OCR 续跑、打印级 PDF 报告与 Obsidian / Notion Markdown 一键导出。
        </p>
      </div>
      <div class="filters">
        <el-input v-model="keyword" placeholder="搜索试卷名或任务号" clearable style="width: 220px" />
        <el-select v-model="statusFilter" style="width: 140px">
          <el-option label="全部状态" value="ALL" />
          <el-option label="已完成" value="SUCCEEDED" />
          <el-option label="部分完成" value="PARTIAL" />
          <el-option label="失败" value="FAILED" />
        </el-select>
      </div>
    </header>

    <div class="paper-card table-wrap">
      <table class="ledger-table num-tabular">
        <thead>
          <tr>
            <th>试卷与任务编号</th>
            <th>页码 / 题数</th>
            <th>状态</th>
            <th>创建时间</th>
            <th style="text-align: right">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="t in filtered" :key="t.id">
            <td>
              <div class="file-title">
                <span>{{ t.fileName }}</span>
                <span class="pill-badge pill-badge--indigo" style="margin-left: 8px; font-size: 10.5px">
                  {{ t.subjectName || subjectStore.getSubjectName(t.subject) }}
                </span>
              </div>
              <div class="file-sub">{{ t.taskNo }} · trace: {{ t.traceId }}</div>
              <div v-if="t.errorMsg" class="err-hint">{{ t.errorMsg }}</div>
            </td>
            <td class="nowrap-cell">
              <div>第 {{ t.pageRange }} 页</div>
              <div class="file-sub">共 {{ t.questionCount ?? '-' }} 题 · 错 {{ t.wrongCount ?? '-' }} 题</div>
            </td>
            <td class="nowrap-cell">
              <span class="pill-badge" :class="statusMeta(t.status).cls">
                {{ statusMeta(t.status).label }} ({{ t.progress }}%)
              </span>
            </td>
            <td class="nowrap-cell">{{ t.createdAt }}</td>
            <td class="ops-cell">
              <div class="ops-wrap">
                <button type="button" class="op-btn op-btn--primary" @click="router.push(`/task/${t.id}`)">
                  <ExternalLink :size="13" />工作台
                </button>
                <button v-if="t.status === 'PARTIAL' || t.status === 'FAILED'" type="button" class="op-btn" @click="handleRetry(t)">
                  <RefreshCw :size="13" />重试
                </button>
                <button type="button" class="op-btn" @click="handleExport(t)">
                  <Download :size="13" />MD
                </button>
                <button type="button" class="op-btn" @click="router.push(`/report/${t.id}`)">
                  <Printer :size="13" />PDF
                </button>
                <button type="button" class="op-btn op-btn--danger" title="逻辑删除" @click="handleDelete(t)">
                  <Trash2 :size="13" />
                </button>
              </div>
            </td>
          </tr>
          <tr v-if="!filtered.length">
            <td colspan="5" class="empty-cell">暂无匹配的试卷解析任务</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.filters {
  display: flex;
  gap: 10px;
}

.table-wrap {
  overflow-x: auto;
  padding: 6px 8px;
}

.ledger-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.ledger-table th {
  text-align: left;
  padding: 13px 14px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-muted);
  border-bottom: 1.5px solid var(--border-strong);
}

.ledger-table td {
  padding: 15px 14px;
  border-bottom: 1px solid var(--border-hairline);
  vertical-align: middle;
}

.file-title {
  font-weight: 600;
  color: var(--ink-primary);
  font-size: 14px;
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
  gap: 6px;
  flex-wrap: nowrap;
}

.op-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 10px;
  border-radius: 7px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-secondary);
  font-size: 12px;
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
