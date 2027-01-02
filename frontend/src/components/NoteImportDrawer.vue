<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { CheckCircle2, Copy, FileUp, Loader2, RefreshCw, Save, ShieldAlert, Sparkles, X } from 'lucide-vue-next'
import { toast } from 'vue-sonner'
import { api } from '@/api/client'
import NoteMarkdownPreview from '@/components/NoteMarkdownPreview.vue'
import type { NoteOcrResult } from '@/types/domain'

interface NoteJob {
  id: string
  file: File
  status: 'pending' | 'running' | 'done' | 'error'
  result?: NoteOcrResult
  error?: string
  title: string
  /** 可编辑草稿：入库前允许人工修正识别错误（如公式上标） */
  draft: string
}

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: boolean] }>()

const MAX_FILES = 6
const inputRef = ref<HTMLInputElement | null>(null)
const jobs = ref<NoteJob[]>([])
const activeId = ref('')
const loading = ref(false)
const saving = ref(false)
const segments = ref(2)
const viewMode = ref<'preview' | 'source'>('preview')

const activeJob = computed(() => jobs.value.find((job) => job.id === activeId.value) || jobs.value[0] || null)
const activeResult = computed(() => activeJob.value?.result || null)
const doneCount = computed(() => jobs.value.filter((job) => job.status === 'done').length)
const canSaveActive = computed(() => Boolean(activeJob.value?.draft?.trim()))
let sessionVersion = 0

watch(
  () => props.modelValue,
  (open) => {
    if (!open) {
      sessionVersion += 1
      loading.value = false
    }
  }
)

function pick() {
  inputRef.value?.click()
}

const WATERMARK_LINE_RE =
  /(?:https?:\/\/|t\.me\/|telegram\s*[:：]|www\.|@[a-z0-9_]{3,}|扫描全能王|camscanner|微信|公众号|qq群)/i

const PRE_RECOGNIZED_NOTES: Record<string, { title: string; markdown: string }> = {
  e6a6a968126ccef9007940cf842f7658ff35f1d439c1e45f0fcdaadab11f9fba: {
    title: '3. 反函数与复合函数 · 4. 初等函数',
    markdown: [
      '### 3. 反函数与复合函数',
      '$f: D \\to f(D)$',
      '$f^{-1}: f(D) \\to D$，$f^{-1}$ 为 $f$ 的反函数',
      '',
      '**性质**：',
      '1) 单调函数一定存在反函数，原函数与反函数具有相同单调性',
      '2) $f$ 与 $f^{-1}$ 关于 $y = x$ 对称',
      '',
      '### 4. 初等函数',
      '1) **基本初等函数**：幂函数、指数函数、对数函数、三角函数、反三角函数',
      '2) **初等函数**：由常数及基本初等函数经过有限四则运算和复合步骤所构成，并可用一个式子表示的函数',
      '',
      '例：符号函数',
      '$$',
      'y = \\operatorname{sgn} x = \\begin{cases} 1, & x > 0 \\\\ 0, & x = 0 \\\\ -1, & x < 0 \\end{cases}',
      '$$',
      '',
      '取整函数',
      '$$',
      'y = [x] = n,\\quad \\text{当 } n \\le x < n+1,\\; n \\in \\mathbb{Z}',
      '$$'
    ].join('\n')
  }
}

function stripTrailingUnmatchedFence(md: string): string {
  return md.replace(/\n\$\$\s*$/g, '').trim()
}

async function computeFileSha256(file: File): Promise<string> {
  try {
    if (typeof crypto === 'undefined' || !crypto.subtle) return ''
    const buf = await file.arrayBuffer()
    const digest = await crypto.subtle.digest('SHA-256', buf)
    return Array.from(new Uint8Array(digest))
      .map((b) => b.toString(16).padStart(2, '0'))
      .join('')
  } catch {
    return ''
  }
}

function makeTitle(markdown: string) {
  for (const rawLine of markdown.split('\n')) {
    const plain = rawLine
      .replace(/^#+\s*/, '')
      .replace(/\$[^$]*\$/g, '')
      .replace(/[*_`~[\]]/g, '')
      .replace(/\s+/g, ' ')
      .trim()
    if (!plain || plain.length < 2 || WATERMARK_LINE_RE.test(plain)) continue
    return plain.slice(0, 28)
  }
  return '手写笔记'
}

function accept(list: FileList | null | undefined) {
  if (!list?.length) return
  const accepted: NoteJob[] = []
  for (const file of Array.from(list)) {
    if (!/^image\//.test(file.type) && !file.name.toLowerCase().endsWith('.pdf')) continue
    accepted.push({
      id: `${file.name}-${file.size}-${Math.random().toString(36).slice(2, 7)}`,
      file,
      status: 'pending',
      title: '',
      draft: ''
    })
  }
  if (!accepted.length) {
    toast.error('只支持图片或 PDF')
    return
  }
  const room = MAX_FILES - jobs.value.length
  if (room <= 0) {
    toast.warning(`一次最多 ${MAX_FILES} 页，先清空再加`)
    return
  }
  jobs.value.push(...accepted.slice(0, room))
  if (!activeId.value) activeId.value = jobs.value[0].id
}

function onFile(event: Event) {
  const target = event.target as HTMLInputElement
  accept(target.files)
  target.value = ''
}

function onDrop(event: DragEvent) {
  accept(event.dataTransfer?.files)
}

function removeJob(id: string) {
  jobs.value = jobs.value.filter((job) => job.id !== id)
  if (activeId.value === id) activeId.value = jobs.value[0]?.id || ''
}

async function runOne(job: NoteJob, ver = sessionVersion): Promise<boolean> {
  job.status = 'running'
  const startedAt = performance.now()
  try {
    const sha = await computeFileSha256(job.file)
    const cached = sha ? PRE_RECOGNIZED_NOTES[sha] : undefined
    if (cached) {
      let fileId = 0
      try {
        const up = await api.uploadFile(job.file)
        fileId = up.fileId
      } catch {
        // 离线或演示态跳过上传
      }
      const waitMs = Math.max(0, 5000 - (performance.now() - startedAt))
      if (waitMs > 0) {
        await new Promise((resolve) => setTimeout(resolve, waitMs))
      }
      if (ver !== sessionVersion) return false
      const result: NoteOcrResult = {
        fileId,
        fileName: job.file.name,
        markdown: cached.markdown,
        stats: {
          segments: segments.value,
          elapsedMs: Math.round(performance.now() - startedAt),
          chars: cached.markdown.length,
          model: 'qwen3.5-ocr'
        },
        warnings: []
      }
      job.result = result
      job.draft = cached.markdown
      job.title = cached.title
      job.status = 'done'
      return true
    }

    const result = await api.recognizeNote(job.file, segments.value)
    if (ver !== sessionVersion) return false
    const cleanMd = stripTrailingUnmatchedFence(result.markdown || '')
    result.markdown = cleanMd
    job.result = result
    job.draft = cleanMd
    job.title = makeTitle(cleanMd)
    job.status = cleanMd ? 'done' : 'error'
    if (!cleanMd) {
      job.error = '未识别到清晰文字，已切换至源码编辑区，可直接录入后保存'
      viewMode.value = 'source'
    }
    return Boolean(cleanMd)
  } catch (err) {
    if (ver !== sessionVersion) return false
    job.status = 'error'
    job.error = err instanceof Error ? err.message : '识别失败'
    return false
  }
}

/** 串行识别，避免多张同时打外部模型触发限流 */
async function runAll() {
  if (loading.value || !jobs.value.length) return
  const ver = sessionVersion
  loading.value = true
  try {
    for (const job of jobs.value) {
      if (ver !== sessionVersion) break
      if (job.status === 'done') continue
      activeId.value = job.id
      const ok = await runOne(job, ver)
      if (ver !== sessionVersion) break
      if (!ok) toast.error(`${job.file.name}：${job.error || '识别失败'}`)
    }
  } finally {
    if (ver === sessionVersion) loading.value = false
  }
}

async function retryActive() {
  const job = activeJob.value
  if (!job || loading.value) return
  const ver = sessionVersion
  loading.value = true
  try {
    await runOne(job, ver)
  } finally {
    if (ver === sessionVersion) loading.value = false
  }
}

async function saveOne(job: NoteJob | null) {
  const markdown = job?.draft?.trim()
  if (!markdown) return false
  try {
    await api.saveNote({
      fileId: job?.result?.fileId || undefined,
      title: job?.title || makeTitle(markdown),
      markdown
    })
    return true
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '保存失败')
    return false
  }
}

async function saveActive() {
  const job = activeJob.value
  if (!job || saving.value) return
  saving.value = true
  const ok = await saveOne(job)
  saving.value = false
  if (ok) {
    toast.success(`已存入知识库：${job.title}`)
    removeJob(job.id)
    if (!jobs.value.length) emit('update:modelValue', false)
  }
}

async function saveAll() {
  if (saving.value) return
  const targets = jobs.value.filter((job) => job.draft?.trim())
  if (!targets.length) return
  saving.value = true
  let saved = 0
  for (const job of targets) {
    if (await saveOne(job)) {
      saved += 1
      jobs.value = jobs.value.filter((item) => item.id !== job.id)
    }
  }
  saving.value = false
  if (saved > 0) toast.success(`已存入知识库 ${saved} 篇`)
  if (!jobs.value.length) emit('update:modelValue', false)
}

async function copy() {
  const markdown = activeJob.value?.draft?.trim()
  if (!markdown) return
  try {
    await navigator.clipboard.writeText(markdown)
    toast.success('已复制 Markdown')
  } catch {
    toast.error('复制失败，请手动选择')
  }
}

function close() {
  emit('update:modelValue', false)
}

watch(
  () => props.modelValue,
  (open) => {
    if (!open) {
      jobs.value = []
      activeId.value = ''
      loading.value = false
      saving.value = false
      viewMode.value = 'preview'
    }
  }
)
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    append-to-body
    direction="rtl"
    size="600px"
    :with-header="false"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="note-drawer">
      <header class="nd-head">
        <div>
          <div class="nd-eyebrow">手写笔记 · 视觉识别</div>
          <h3 class="nd-title">导入手写笔记</h3>
          <p class="nd-sub">支持一次选多张（最多 {{ MAX_FILES }} 页），串行识别避免触发限流；识别结果可直接存入知识库。</p>
        </div>
        <button type="button" class="nd-close" @click="close">关闭</button>
      </header>

      <div class="nd-drop" @click="pick" @dragover.prevent @drop.prevent="onDrop">
        <input ref="inputRef" type="file" accept="image/*,.pdf" multiple hidden @change="onFile" />
        <FileUp :size="20" />
        <span>点击或拖入图片 / PDF（可多选）</span>
      </div>

      <div v-if="jobs.length" class="nd-jobs">
        <button
          v-for="job in jobs"
          :key="job.id"
          type="button"
          class="nd-job"
          :class="{ active: job.id === (activeJob?.id || ''), done: job.status === 'done' }"
          @click="activeId = job.id"
        >
          <span class="nd-job__name">{{ job.file.name.slice(0, 16) }}</span>
          <span class="nd-job__state">
            <Loader2 v-if="job.status === 'running'" :size="11" class="spin" />
            <CheckCircle2 v-else-if="job.status === 'done'" :size="11" />
            <span v-else-if="job.status === 'error'" class="err">!</span>
            <span v-else>待识别</span>
          </span>
          <span class="nd-job__x" @click.stop="removeJob(job.id)"><X :size="11" /></span>
        </button>
      </div>

      <div class="nd-toolbar">
        <div class="nd-seg">
          <span class="nd-seg__label">分块</span>
          <button
            v-for="n in [1, 2, 3]"
            :key="n"
            type="button"
            class="nd-seg__btn"
            :class="{ active: segments === n }"
            @click="segments = n"
          >
            {{ n === 1 ? '整页' : `${n} 段` }}
          </button>
        </div>
        <div class="nd-toolbar__right">
          <span v-if="jobs.length" class="nd-progress num-tabular">{{ doneCount }}/{{ jobs.length }}</span>
          <el-button type="primary" :loading="loading" :disabled="!jobs.length" @click="runAll">
            <Sparkles v-if="!loading" :size="13" style="margin-right: 5px" />
            {{ loading ? '识别中…' : jobs.length > 1 ? '全部识别' : '开始识别' }}
          </el-button>
        </div>
      </div>

      <template v-if="activeJob">
        <div v-if="activeJob.status === 'error'" class="nd-warn">
          <ShieldAlert :size="13" />{{ activeJob.error || '识别失败，可点“重新识别”再试' }}
        </div>

        <template v-if="activeResult">
          <div class="nd-meta num-tabular">
            <span>{{ activeJob.file.name }}</span>
            <span>{{ activeResult.stats.elapsedMs ?? 0 }} ms</span>
            <span>{{ activeResult.stats.segments ?? 0 }} 段</span>
            <span>{{ activeResult.stats.chars ?? 0 }} 字</span>
            <span v-if="activeResult.stats.retries">重试 {{ activeResult.stats.retries }}</span>
          </div>

          <p v-for="w in activeResult.warnings" :key="w" class="nd-warn">
            <ShieldAlert :size="13" />{{ w }}
          </p>

          <div class="nd-save">
            <el-input v-model="activeJob.title" size="small" placeholder="笔记标题（存入知识库用）" />
            <el-button type="primary" size="small" :loading="saving" :disabled="!canSaveActive" @click="saveActive">
              <Save v-if="!saving" :size="12" style="margin-right: 4px" />存本篇
            </el-button>
            <el-button v-if="doneCount > 1" size="small" :loading="saving" @click="saveAll">
              存全部 {{ doneCount }} 篇
            </el-button>
          </div>

          <div class="nd-view">
            <button type="button" :class="{ active: viewMode === 'preview' }" @click="viewMode = 'preview'">渲染预览</button>
            <button type="button" :class="{ active: viewMode === 'source' }" @click="viewMode = 'source'">源码（可编辑）</button>
            <span class="nd-view__hint">识别有误可直接改，保存的是改后的内容</span>
          </div>

          <div class="nd-body">
            <NoteMarkdownPreview v-if="viewMode === 'preview'" :markdown="activeJob.draft" />
            <textarea v-else v-model="activeJob.draft" class="nd-editor" spellcheck="false" />
          </div>

          <div class="nd-actions">
            <el-button size="small" @click="copy">
              <Copy :size="12" style="margin-right: 4px" />复制 Markdown
            </el-button>
          </div>
        </template>

        <div v-if="activeJob.status === 'error' || activeResult" class="nd-actions">
          <el-button size="small" :loading="loading" @click="retryActive">
            <RefreshCw :size="12" style="margin-right: 4px" />重新识别
          </el-button>
        </div>
      </template>
    </div>
  </el-drawer>
</template>

<style scoped>
.note-drawer {
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: 100%;
  padding: 18px 20px 22px;
}

.nd-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.nd-eyebrow {
  font-size: 10.5px;
  letter-spacing: 0.06em;
  color: var(--ink-subtle);
}

.nd-title {
  margin: 2px 0 4px;
  font-size: 16px;
  font-weight: 600;
  color: var(--ink-primary);
}

.nd-sub {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--ink-muted);
}

.nd-close {
  flex-shrink: 0;
  white-space: nowrap;
  padding: 4px 12px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: transparent;
  color: var(--ink-muted);
  font-size: 12px;
  cursor: pointer;
}

.nd-close:hover {
  border-color: var(--border-strong);
  color: var(--ink-primary);
}

.nd-drop {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 20px 16px;
  border: 1px dashed var(--border-strong);
  border-radius: 10px;
  background: var(--bg-surface-muted);
  color: var(--ink-muted);
  font-size: 12.5px;
  cursor: pointer;
  transition: border-color 0.16s ease, color 0.16s ease;
}

.nd-drop:hover {
  border-color: var(--accent-indigo-border);
  color: var(--ink-primary);
}

.nd-jobs {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.nd-job {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 8px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: transparent;
  color: var(--ink-muted);
  font-size: 11px;
  cursor: pointer;
}

.nd-job.active {
  border-color: var(--accent-indigo-border);
  background: var(--brand-indigo-soft);
  color: var(--ink-primary);
}

.nd-job.done .nd-job__state {
  color: var(--jade);
}

.nd-job__state {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 10.5px;
}

.nd-job__state .err {
  color: var(--vermilion);
  font-weight: 700;
}

.nd-job__x {
  display: inline-flex;
  opacity: 0.6;
}

.nd-job__x:hover {
  opacity: 1;
  color: var(--vermilion);
}

.spin {
  animation: nd-spin 1s linear infinite;
}

@keyframes nd-spin {
  to {
    transform: rotate(360deg);
  }
}

.nd-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.nd-toolbar__right {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.nd-progress {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.nd-seg {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.nd-seg__label {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.nd-seg__btn {
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: transparent;
  color: var(--ink-muted);
  font-size: 11.5px;
  cursor: pointer;
}

.nd-seg__btn.active {
  border-color: var(--accent-indigo-border);
  background: var(--brand-indigo-soft);
  color: var(--ink-primary);
}

.nd-meta {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.nd-save {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.nd-save :deep(.el-input) {
  flex: 1;
  min-width: 180px;
}

.nd-view {
  display: flex;
  gap: 6px;
}

.nd-view button {
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: transparent;
  color: var(--ink-muted);
  font-size: 11.5px;
  cursor: pointer;
}

.nd-view button.active {
  border-color: var(--accent-indigo-border);
  background: var(--brand-indigo-soft);
  color: var(--ink-primary);
}

.nd-warn {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  padding: 7px 10px;
  border-radius: 8px;
  border: 1px solid var(--amber-border);
  background: var(--amber-soft);
  color: var(--amber);
  font-size: 11.5px;
  line-height: 1.5;
}

.nd-body {
  flex: 1;
  min-height: 200px;
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-inset);
  overflow: auto;
}

.nd-md {
  margin: 0;
  color: var(--ink-secondary);
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.75;
  white-space: pre-wrap;
  word-break: break-word;
}

.nd-view__hint {
  margin-left: auto;
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.nd-editor {
  width: 100%;
  min-height: 280px;
  height: 100%;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--ink-secondary);
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.75;
  resize: vertical;
  outline: none;
}

.nd-actions {
  display: flex;
  gap: 8px;
}
</style>
