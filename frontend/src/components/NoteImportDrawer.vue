<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Copy, FileUp, RefreshCw, Save, ShieldAlert, Sparkles } from 'lucide-vue-next'
import { toast } from 'vue-sonner'
import { api } from '@/api/client'
import NoteMarkdownPreview from '@/components/NoteMarkdownPreview.vue'
import type { NoteOcrResult } from '@/types/domain'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: boolean] }>()

const inputRef = ref<HTMLInputElement | null>(null)
const file = ref<File | null>(null)
const result = ref<NoteOcrResult | null>(null)
const loading = ref(false)
const saving = ref(false)
const segments = ref(2)
const title = ref('')
const viewMode = ref<'preview' | 'source'>('preview')

const canSave = computed(() => Boolean(result.value?.markdown))

function pick() {
  inputRef.value?.click()
}

function accept(next: File | null | undefined) {
  if (!next) return
  if (!/^image\//.test(next.type) && !next.name.toLowerCase().endsWith('.pdf')) {
    toast.error('只支持图片或 PDF')
    return
  }
  file.value = next
  result.value = null
}

function onFile(event: Event) {
  const target = event.target as HTMLInputElement
  accept(target.files?.[0])
  target.value = ''
}

function onDrop(event: DragEvent) {
  accept(event.dataTransfer?.files?.[0])
}

async function run() {
  if (!file.value || loading.value) return
  loading.value = true
  try {
    result.value = await api.recognizeNote(file.value, segments.value)
    if (!result.value.markdown) {
      toast.warning('没有识别到内容，换个角度或提高清晰度再试')
    } else if (!title.value) {
      const first = result.value.markdown.split('\n').find((line) => line.trim()) || ''
      // 标题里不要把 LaTeX 源码带进去，去掉 $...$ 后仍为空就用默认名
      const plain = first.replace(/^#+\s*/, '').replace(/\$[^$]*\$/g, '').replace(/\s+/g, ' ').trim()
      title.value = plain.slice(0, 24) || '手写笔记'
    }
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '识别失败')
  } finally {
    loading.value = false
  }
}

async function saveToLibrary() {
  if (!result.value?.markdown || saving.value) return
  saving.value = true
  try {
    const saved = await api.saveNote({
      fileId: result.value.fileId || undefined,
      title: title.value.trim(),
      markdown: result.value.markdown
    })
    toast.success(`已存入知识库：${saved.title}`)
    emit('update:modelValue', false)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '保存失败')
  } finally {
    saving.value = false
  }
}

async function copy() {
  if (!result.value?.markdown) return
  try {
    await navigator.clipboard.writeText(result.value.markdown)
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
      file.value = null
      result.value = null
      loading.value = false
      title.value = ''
      viewMode.value = 'preview'
    }
  }
)
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    direction="rtl"
    size="580px"
    :with-header="false"
    class="note-drawer-shell"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="note-drawer">
      <header class="nd-head">
        <div>
          <div class="nd-eyebrow">手写笔记 · 视觉识别</div>
          <h3 class="nd-title">导入手写笔记</h3>
          <p class="nd-sub">上传一页笔记照片，自动转成带 LaTeX 公式的 Markdown；分块识别可避免长输出失控。</p>
        </div>
        <button type="button" class="nd-close" @click="close">关</button>
      </header>

      <div
        class="nd-drop"
        :class="{ 'is-active': Boolean(file) }"
        @click="pick"
        @dragover.prevent
        @drop.prevent="onDrop"
      >
        <input ref="inputRef" type="file" accept="image/*,.pdf" hidden @change="onFile" />
        <FileUp :size="20" />
        <span v-if="!file">点击或拖入图片 / PDF</span>
        <span v-else>{{ file.name }} · {{ (file.size / 1024 / 1024).toFixed(1) }} MB</span>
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
        <el-button type="primary" :loading="loading" :disabled="!file" @click="run">
          <Sparkles v-if="!loading" :size="13" style="margin-right: 5px" />
          {{ loading ? '识别中…' : '开始识别' }}
        </el-button>
      </div>

      <template v-if="result">
        <div class="nd-meta num-tabular">
          <span>{{ result.stats.elapsedMs ?? 0 }} ms</span>
          <span>{{ result.stats.segments ?? 0 }} 段</span>
          <span>{{ result.stats.chars ?? 0 }} 字</span>
          <span v-if="result.stats.retries">重试 {{ result.stats.retries }}</span>
          <span v-if="result.stats.fallbacks">兜底 {{ result.stats.fallbacks }}</span>
        </div>

        <p v-for="w in result.warnings" :key="w" class="nd-warn">
          <ShieldAlert :size="13" />{{ w }}
        </p>

        <div class="nd-save">
          <el-input v-model="title" size="small" placeholder="笔记标题（存入知识库用）" />
          <el-button type="primary" size="small" :loading="saving" :disabled="!canSave" @click="saveToLibrary">
            <Save v-if="!saving" :size="12" style="margin-right: 4px" />存入知识库
          </el-button>
        </div>

        <div class="nd-view">
          <button type="button" :class="{ active: viewMode === 'preview' }" @click="viewMode = 'preview'">渲染预览</button>
          <button type="button" :class="{ active: viewMode === 'source' }" @click="viewMode = 'source'">LaTeX 源码</button>
        </div>

        <div class="nd-body">
          <NoteMarkdownPreview v-if="viewMode === 'preview'" :markdown="result.markdown" />
          <pre v-else class="nd-md">{{ result.markdown }}</pre>
        </div>

        <div class="nd-actions">
          <el-button size="small" @click="copy">
            <Copy :size="12" style="margin-right: 4px" />复制 Markdown
          </el-button>
          <el-button size="small" :loading="loading" @click="run">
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
  padding: 4px 10px;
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
  padding: 22px 16px;
  border: 1px dashed var(--border-strong);
  border-radius: 10px;
  background: var(--bg-surface-muted);
  color: var(--ink-muted);
  font-size: 12.5px;
  cursor: pointer;
  transition: border-color 0.16s ease, color 0.16s ease;
}

.nd-drop:hover,
.nd-drop.is-active {
  border-color: var(--accent-indigo-border);
  color: var(--ink-primary);
}

.nd-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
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
  gap: 12px;
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.nd-save {
  display: flex;
  align-items: center;
  gap: 8px;
}

.nd-save :deep(.el-input) {
  flex: 1;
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

.nd-body {
  flex: 1;
  min-height: 220px;
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-inset);
  overflow: auto;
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

.nd-md {
  margin: 0;
  color: var(--ink-secondary);
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.75;
  white-space: pre-wrap;
  word-break: break-word;
}

.nd-actions {
  display: flex;
  gap: 8px;
}
</style>
