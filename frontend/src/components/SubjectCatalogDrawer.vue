<script setup lang="ts">
import { computed } from 'vue'
import { Check, Layers, Sparkles } from 'lucide-vue-next'
import { useSubjectStore } from '@/stores/subject'

defineProps<{
  modelValue: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
}>()

const subjectStore = useSubjectStore()

const totalKps = computed(() => subjectStore.packs.reduce((s, p) => s + p.kpCount, 0))
const totalCards = computed(() => subjectStore.packs.reduce((s, p) => s + p.chunkCount, 0))
const totalEdges = computed(() => subjectStore.packs.reduce((s, p) => s + p.edgeCount, 0))

function selectPack(code: string) {
  subjectStore.setActiveSubject(code)
  emit('update:modelValue', false)
}
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    size="640px"
    :with-header="false"
    @update:model-value="(v: boolean) => emit('update:modelValue', v)"
  >
    <div class="catalog-drawer">
      <header class="catalog-head">
        <div>
          <div class="catalog-eyebrow">MODULAR SUBJECT PACKS · SHARDED FAISS (LRU ≤ 3)</div>
          <h2 class="catalog-title">全学段 · 多学科知识包注册表</h2>
          <p class="catalog-sub">
            底层视觉脱敏、引用双校验、先修回溯与 FSRS 引擎完全学科无关；按学科分片懒加载 FAISS 索引，单机 8 GB 内存下亦可无缝切换初中、高中与大学考研课程。
          </p>
        </div>
        <button type="button" class="close-btn" @click="emit('update:modelValue', false)">关闭</button>
      </header>

      <div class="summary-strip num-tabular">
        <div class="sum-cell">
          <span class="sum-label">已注册示范包</span>
          <strong class="sum-val">{{ subjectStore.packs.length }} 学科</strong>
        </div>
        <div class="sum-cell">
          <span class="sum-label">已入库知识点</span>
          <strong class="sum-val">{{ totalKps.toLocaleString() }}</strong>
        </div>
        <div class="sum-cell">
          <span class="sum-label">分片知识卡片</span>
          <strong class="sum-val">{{ totalCards.toLocaleString() }}</strong>
        </div>
        <div class="sum-cell">
          <span class="sum-label">先修依赖边</span>
          <strong class="sum-val">{{ totalEdges.toLocaleString() }}</strong>
        </div>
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

      <section v-for="[stage, items] in subjectStore.groupedPacks" :key="stage" class="stage-section">
        <div class="stage-title">
          <Sparkles :size="13" />
          <span>{{ stage }}</span>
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
                <div class="pack-code num-tabular">{{ pack.code }} · {{ pack.category }}</div>
              </div>
              <span v-if="subjectStore.activeSubject === pack.code" class="active-tag">当前视角</span>
              <span v-else-if="pack.hasMathFormula" class="formula-tag">KaTeX</span>
            </div>
            <p class="pack-desc">{{ pack.description }}</p>
            <div class="pack-stats num-tabular">
              <span>{{ pack.kpCount }} 知识点</span>
              <span>{{ pack.chunkCount }} 卡片</span>
              <span>{{ pack.edgeCount }} 先修边</span>
            </div>
            <div class="pack-lic">{{ pack.sourceLicense }}</div>
          </article>
        </div>
      </section>

      <footer class="catalog-footer">
        <strong>一键全量扩展能力：</strong>本机已集成 <code>cn-math-taxonomy</code> 完整 K-12 11 学科（小/初/高共 4,234 知识点、6,671 先修边、17,104 题），可通过 <code>import_taxonomy.py --all-k12</code> 扩展启用；并支持按统一 JSON 协议挂载任意大学专业课（如 <code>cs_408</code>）。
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
  grid-template-columns: repeat(4, 1fr);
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
}

.sum-val {
  font-family: var(--font-mono);
  font-size: 16px;
  color: var(--brand-indigo);
}

.all-row {
  margin-bottom: 18px;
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
</style>
