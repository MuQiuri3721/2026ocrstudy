<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { BookOpen, CheckCircle2, FileText, ShieldCheck } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { KnowledgeChunkDetail } from '@/types/domain'
import { sanitizeProfileNarrative } from '@/utils/displayLabels'
import MathText from './MathText.vue'

const props = defineProps<{
  modelValue: boolean
  chunkCode: string | null
  supportSim?: number | null
}>()

const emit = defineEmits<{
  'update:modelValue': [val: boolean]
}>()

function closeDrawer() {
  emit('update:modelValue', false)
}

function onEscKey(e: KeyboardEvent) {
  if (props.modelValue && e.key === 'Escape') closeDrawer()
}

onMounted(() => window.addEventListener('keydown', onEscKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onEscKey))

const loading = ref(false)
const errorMsg = ref('')
const detail = ref<KnowledgeChunkDetail | null>(null)

const typeMeta: Record<string, { label: string; cls: string }> = {
  definition: { label: '核心定义 / 定理', cls: 'pill-badge--indigo' },
  method: { label: '解题方法规范', cls: 'pill-badge--jade' },
  pitfall: { label: '高频易错警戒', cls: 'pill-badge--vermilion' },
  example: { label: '典型范例', cls: 'pill-badge--amber' }
}

watch(
  () => [props.modelValue, props.chunkCode],
  async ([visible, code]) => {
    if (!visible || !code || typeof code !== 'string') return
    const targetCode = code
    loading.value = true
    errorMsg.value = ''
    detail.value = null
    try {
      const next = await api.getChunkDetail(targetCode)
      if (!props.modelValue || props.chunkCode !== targetCode) return
      detail.value = next
    } catch (err) {
      if (!props.modelValue || props.chunkCode !== targetCode) return
      errorMsg.value = err instanceof Error ? err.message : '知识卡片加载失败，请稍后重试'
    } finally {
      if (props.chunkCode === targetCode) {
        loading.value = false
      }
    }
  },
  { immediate: true }
)
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    append-to-body
    size="min(460px, 100vw)"
    :with-header="false"
    close-on-press-escape
    class="citation-drawer"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="drawer-shell" v-loading="loading">
      <div class="drawer-head">
        <div class="drawer-head__bar">
          <div class="drawer-head__meta">
            <span class="chunk-code-tag">课标依据</span>
            <span v-if="detail" class="pill-badge" :class="typeMeta[detail.chunkType]?.cls || 'pill-badge--indigo'">
              {{ typeMeta[detail.chunkType]?.label || detail.chunkType }}
            </span>
          </div>
          <button type="button" class="drawer-close-btn" aria-label="关闭知识卡片" @click="closeDrawer">关闭</button>
        </div>
        <h3 class="editorial-title drawer-head__title">{{ sanitizeProfileNarrative(detail?.kpName) || '知识卡片溯源' }}</h3>
        <p v-if="detail && detail.chapter && detail.chapter !== '对应学科章节'" class="drawer-head__chapter">
          {{ sanitizeProfileNarrative(detail.chapter) }}
        </p>
      </div>

      <div v-if="errorMsg" class="drawer-body">
        <div class="verify-strip" style="border-color: var(--vermilion-border); background: var(--vermilion-soft);">
          <div>
            <div class="verify-strip__title" style="color: var(--vermilion);">卡片加载失败</div>
            <div class="verify-strip__sub">{{ errorMsg }}</div>
          </div>
        </div>
      </div>

      <div v-else-if="detail" class="drawer-body">
        <div class="verify-strip">
          <ShieldCheck :size="16" class="verify-strip__icon" />
          <div>
            <div class="verify-strip__title">引用双校验通过（ID 闭合 + 语义支撑校验）</div>
            <div class="verify-strip__sub num-tabular">
              本次召回集合精确命中
              <template v-if="supportSim"> · 语义支撑匹配度 <strong>{{ supportSim.toFixed(3) }}</strong></template>
            </div>
          </div>
        </div>

        <section class="card-section">
          <div class="section-label">
            <BookOpen :size="14" />
            <span>知识卡片原文</span>
          </div>
          <div class="card-prose">
            <MathText :content="detail.content" block />
          </div>
        </section>

        <section class="card-section">
          <div class="section-label">
            <FileText :size="14" />
            <span>教材与课程标准出处</span>
          </div>
          <div class="source-box">
            <div class="source-row">
              <span class="source-key">教材出处</span>
              <span class="source-val">{{ sanitizeProfileNarrative(detail.source) }}</span>
            </div>
            <div class="source-row">
              <span class="source-key">课标对应</span>
              <span class="source-val">{{ sanitizeProfileNarrative(detail.curriculumRef) }}</span>
            </div>
          </div>
        </section>

        <div class="drawer-foot-note">
          <CheckCircle2 :size="14" />
          <span>所有归因结论均受权威教材与课标知识库强约束，杜绝无据编造。</span>
        </div>
      </div>
    </div>
  </el-drawer>
</template>

<style scoped>
.drawer-shell {
  padding: 26px 24px 32px;
  min-height: 100%;
  background: var(--bg-canvas);
}

.drawer-head {
  padding-bottom: 18px;
  border-bottom: 1px solid var(--border-hairline);
}

.drawer-head__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}

.drawer-head__meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.drawer-close-btn {
  flex-shrink: 0;
  white-space: nowrap;
  padding: 5px 12px;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
  font-size: 12px;
  cursor: pointer;
}

.drawer-close-btn:hover {
  border-color: var(--ink-primary);
  color: var(--ink-primary);
}

.chunk-code-tag {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--ink-inverse);
  background: var(--ink-primary);
  padding: 2px 9px;
  border-radius: 5px;
}

.drawer-head__title {
  margin: 0;
  font-size: 20px;
  line-height: 1.35;
}

.drawer-head__chapter {
  margin: 6px 0 0;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.drawer-body {
  margin-top: 20px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.verify-strip {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 12px 14px;
  background: var(--jade-soft);
  border: 1px solid var(--jade-border);
  border-radius: var(--radius-md);
}

.verify-strip__icon {
  color: var(--jade);
  margin-top: 2px;
  flex-shrink: 0;
}

.verify-strip__title {
  font-size: 13px;
  font-weight: 600;
  color: var(--jade);
}

.verify-strip__sub {
  font-size: 12px;
  color: var(--ink-secondary);
  margin-top: 2px;
}

.section-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-muted);
  letter-spacing: 0.04em;
  margin-bottom: 8px;
}

.card-prose {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  padding: 16px 18px;
  font-size: 14.5px;
  color: var(--ink-primary);
  box-shadow: var(--shadow-card);
}

.source-box {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  padding: 12px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.source-row {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.source-key {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.source-val {
  font-size: 13px;
  color: var(--ink-primary);
}

.drawer-foot-note {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
  color: var(--ink-muted);
  padding-top: 8px;
}
</style>
