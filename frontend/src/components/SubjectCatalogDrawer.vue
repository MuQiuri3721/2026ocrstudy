<script setup lang="ts">
import { computed, ref } from 'vue'
import { Check, Layers, Search, Sparkles } from 'lucide-vue-next'
import { toast } from 'vue-sonner'
import { formatCategoryLabel } from '@/utils/displayLabels'
import { useSubjectStore } from '@/stores/subject'

defineProps<{
  modelValue: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
}>()

const subjectStore = useSubjectStore()
const searchQuery = ref('')

const totalKps = computed(() => subjectStore.packs.reduce((s, p) => s + p.kpCount, 0))
const totalCards = computed(() => subjectStore.packs.reduce((s, p) => s + p.chunkCount, 0))
const totalEdges = computed(() => subjectStore.packs.reduce((s, p) => s + p.edgeCount, 0))
const universityCount = computed(() => subjectStore.packs.filter((p) => p.stage === '大学 / 考研').length)

const filteredGroupedPacks = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) return subjectStore.groupedPacks
  return subjectStore.groupedPacks
    .map(([stage, items]) => {
      const matched = items.filter(
        (p) =>
          p.name.toLowerCase().includes(q) ||
          p.code.toLowerCase().includes(q) ||
          p.category.toLowerCase().includes(q) ||
          p.description.toLowerCase().includes(q) ||
          stage.toLowerCase().includes(q)
      )
      return [stage, matched] as [string, typeof items]
    })
    .filter(([, items]) => items.length > 0)
})

function selectPack(code: string) {
  subjectStore.setActiveSubject(code)
  toast.info(code === 'all' ? '已切换至「全学段聚合」视角' : `已切换至「${subjectStore.getSubjectName(code)}」学科视角`)
  emit('update:modelValue', false)
}
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    append-to-body
    size="640px"
    :with-header="false"
    @update:model-value="(v: boolean) => emit('update:modelValue', v)"
  >
    <div class="catalog-drawer">
      <header class="catalog-head">
        <div>
          <div class="catalog-eyebrow">大学生核心课程优先 · 多学科知识库</div>
          <h2 class="catalog-title">多学科知识包总览</h2>
          <p class="catalog-sub">
            重点覆盖高数、线代、概率论、离散数学、数据库、软件工程、408、C 语言、大物、数电、模电等 {{ universityCount }} 门大学核心课程，同时兼容初高中先修回溯。
          </p>
        </div>
        <button type="button" class="close-btn" @click="emit('update:modelValue', false)">关闭</button>
      </header>

      <div class="summary-strip num-tabular">
        <div class="sum-cell">
          <span class="sum-label">已入库学科</span>
          <strong class="sum-val">{{ subjectStore.packs.length }} 学科</strong>
        </div>
        <div class="sum-cell">
          <span class="sum-label">已入库知识点</span>
          <strong class="sum-val">{{ totalKps.toLocaleString() }}</strong>
        </div>
        <div class="sum-cell">
          <span class="sum-label">知识卡片</span>
          <strong class="sum-val">{{ totalCards.toLocaleString() }}</strong>
        </div>
        <div class="sum-cell">
          <span class="sum-label">先修依赖边</span>
          <strong class="sum-val">{{ totalEdges.toLocaleString() }}</strong>
        </div>
      </div>

      <div class="search-row">
        <Search :size="14" class="search-icon" />
        <input
          v-model="searchQuery"
          type="search"
          class="search-input"
          placeholder="搜索学科（如：高数、数据库、408…）"
        />
      </div>

      <div class="all-row">
        <button
          type="button"
          class="all-btn"
          :class="{ active: subjectStore.activeSubject === 'all' }"
          @click="selectPack('all')"
        >
          <Layers :size="15" />
          <span>全部学段与学科聚合视角（展示所有课程任务与错题）</span>
          <Check v-if="subjectStore.activeSubject === 'all'" :size="15" class="check-icon" />
        </button>
      </div>

      <section v-for="[stage, items] in filteredGroupedPacks" :key="stage" class="stage-section">
        <div class="stage-title">
          <Sparkles :size="13" />
          <span>{{ stage }}</span>
          <span v-if="stage === '大学 / 考研'" class="stage-pill">大学生核心 · {{ items.length }} 门</span>
        </div>
        <div class="pack-grid">
          <article
            v-for="pack in items"
            :key="pack.code"
            class="pack-card"
            :class="{ active: subjectStore.activeSubject === pack.code }"
            @click="selectPack(pack.code)"
          >
            <div class="pack-top">
              <div>
                <div class="pack-name">{{ pack.name }}</div>
                <div class="pack-code num-tabular">{{ formatCategoryLabel(pack.category) }}</div>
              </div>
              <span v-if="subjectStore.activeSubject === pack.code" class="active-tag">当前视角</span>
              <span v-else-if="pack.hasMathFormula" class="formula-tag">公式支持</span>
            </div>
            <p class="pack-desc">{{ pack.description }}</p>
            <div class="pack-stats num-tabular">
              <span>{{ pack.kpCount }} 知识点</span>
              <span>{{ pack.chunkCount }} 卡片</span>
              <span>{{ pack.edgeCount }} 先修边</span>
            </div>
          </article>
        </div>
      </section>

      <footer class="catalog-footer">
        <strong>全学段知识体系支持：</strong>已覆盖小学、初中、高中与大学/考研主流学科，各学科均内置先修依赖图谱、课标知识卡片与错因变式题库。
      </footer>
    </div>
  </el-drawer>
</template>

<style scoped>
.catalog-drawer {
  padding: 24px 26px 32px;
  color: var(--ink-primary);
  background: var(--bg-surface);
  min-height: 100%;
}

.catalog-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-hairline);
}

.catalog-eyebrow {
  font-family: var(--font-mono);
  font-size: 10.5px;
  letter-spacing: 0.1em;
  color: var(--ink-muted);
  margin-bottom: 4px;
}

.catalog-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 700;
}

.catalog-sub {
  margin: 6px 0 0;
  font-size: 12.5px;
  color: var(--ink-secondary);
  line-height: 1.55;
}

.close-btn {
  flex-shrink: 0;
  padding: 5px 12px;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
  font-size: 12px;
  cursor: pointer;
}

.summary-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin: 16px 0 14px;
}

.sum-cell {
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.sum-label {
  font-size: 11px;
  color: var(--ink-muted);
  white-space: nowrap;
}

@media (max-width: 640px) {
  .summary-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.sum-val {
  font-family: var(--font-mono);
  font-size: 16px;
  color: var(--brand-indigo);
}

.all-row {
  margin-bottom: 18px;
}

.search-row {
  position: relative;
  display: flex;
  align-items: center;
  margin-bottom: 12px;
}

.search-icon {
  position: absolute;
  left: 12px;
  color: var(--ink-muted);
  pointer-events: none;
}

.search-input {
  width: 100%;
  padding: 9px 12px 9px 34px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-strong);
  background: var(--bg-surface-muted);
  color: var(--ink-primary);
  font-size: 12.5px;
  outline: none;
}

.search-input:focus {
  border-color: var(--brand-indigo);
}

.stage-pill {
  margin-left: 4px;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 600;
  color: #7dd3fc;
  background: rgba(56, 189, 248, 0.14);
  border: 1px solid rgba(56, 189, 248, 0.3);
}

.all-btn {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-strong);
  background: var(--bg-surface-muted);
  color: var(--ink-primary);
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s ease;
}

.all-btn:hover,
.all-btn.active {
  border-color: var(--brand-indigo);
  background: var(--brand-indigo-soft);
  color: var(--brand-indigo);
}

.check-icon {
  margin-left: auto;
}

.stage-section + .stage-section {
  margin-top: 18px;
}

.stage-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--brand-indigo);
  margin-bottom: 10px;
  letter-spacing: 0.04em;
}

.pack-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.pack-card {
  padding: 12px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.pack-card:hover {
  border-color: var(--brand-indigo);
  background: var(--bg-surface);
}

.pack-card.active {
  border-color: var(--brand-indigo);
  background: var(--brand-indigo-soft);
}

.pack-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}

.pack-name {
  font-size: 14px;
  font-weight: 700;
  color: var(--ink-primary);
}

.pack-code {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--ink-muted);
  margin-top: 1px;
}

.active-tag {
  font-size: 10.5px;
  padding: 2px 7px;
  border-radius: 999px;
  background: var(--brand-indigo);
  color: #FFFFFF;
  font-weight: 600;
}

.formula-tag {
  font-family: var(--font-mono);
  font-size: 10px;
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--bg-surface-inset);
  color: var(--ink-secondary);
}

.pack-desc {
  margin: 8px 0;
  font-size: 11.5px;
  color: var(--ink-secondary);
  line-height: 1.5;
}

.pack-stats {
  display: flex;
  gap: 10px;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-primary);
  font-weight: 600;
}

.pack-lic {
  margin-top: 5px;
  font-size: 10.5px;
  color: var(--ink-muted);
}

.catalog-footer {
  margin-top: 22px;
  padding-top: 14px;
  border-top: 1px solid var(--border-hairline);
  font-size: 11.5px;
  color: var(--ink-secondary);
  line-height: 1.65;
}

.catalog-footer code {
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 1px 4px;
  border-radius: 3px;
  background: var(--bg-surface-inset);
}

@media (max-width: 640px) {
  .catalog-drawer {
    padding: 16px 14px 24px;
  }
  .catalog-head {
    padding-bottom: 12px;
    gap: 10px;
  }
  .catalog-title {
    font-size: 17px;
  }
  .catalog-sub,
  .catalog-footer {
    display: none;
  }
  .summary-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
    margin: 12px 0;
  }
  .sum-cell {
    padding: 8px 10px;
    flex-direction: row;
    align-items: baseline;
    justify-content: space-between;
    gap: 6px;
  }
  .sum-val {
    font-size: 14.5px;
    white-space: nowrap;
  }
  .all-row {
    margin-bottom: 14px;
  }
  .all-btn {
    padding: 10px 12px;
    font-size: 12.5px;
    text-align: left;
  }
  .pack-grid {
    grid-template-columns: 1fr;
    gap: 8px;
  }
  .pack-card {
    padding: 11px 12px;
  }
  .pack-desc {
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    margin: 6px 0;
  }
}
</style>
