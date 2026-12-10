<script setup lang="ts">
import { computed, ref } from 'vue'
import { Columns2, Eye, ShieldAlert, ZoomIn, ZoomOut } from 'lucide-vue-next'
import type { DocPageItem, QuestionItem } from '@/types/domain'

const props = defineProps<{
  page: DocPageItem
  questions: QuestionItem[]
  selectedQuestionId: number | null
}>()

const emit = defineEmits<{
  selectQuestion: [id: number]
}>()

type ViewMode = 'compare' | 'processed' | 'raw'
const viewMode = ref<ViewMode>('compare')
const splitPercent = ref<number>(52)
const showBboxes = ref<boolean>(true)
const zoom = ref<number>(1)

const pageQuestions = computed(() => props.questions.filter((q) => q.pageNo === props.page.pageNo))

function boxColor(q: QuestionItem): { stroke: string; fill: string } {
  if (q.id === props.selectedQuestionId) {
    return { stroke: '#1D3B63', fill: 'rgba(29, 59, 99, 0.14)' }
  }
  if (q.needsReview) {
    return { stroke: '#B54708', fill: 'rgba(178, 106, 14, 0.12)' }
  }
  if (q.markType === 'wrong') {
    return { stroke: '#B42318', fill: 'rgba(198, 59, 43, 0.08)' }
  }
  if (q.markType === 'half') {
    return { stroke: '#B54708', fill: 'rgba(178, 106, 14, 0.08)' }
  }
  return { stroke: '#1B7A58', fill: 'rgba(27, 122, 88, 0.06)' }
}

function adjustZoom(delta: number) {
  zoom.value = Number(Math.min(1.6, Math.max(0.8, zoom.value + delta)).toFixed(2))
}
</script>

<template>
  <div class="viewer-shell paper-card">
    <div class="viewer-toolbar">
      <div class="mode-group">
        <button
          type="button"
          class="mode-btn"
          :class="{ active: viewMode === 'compare' }"
          @click="viewMode = 'compare'"
        >
          <Columns2 :size="13" />
          <span>对比</span>
        </button>
        <button
          type="button"
          class="mode-btn"
          :class="{ active: viewMode === 'processed' }"
          @click="viewMode = 'processed'"
        >
          <ShieldAlert :size="13" />
          <span>矫正图</span>
        </button>
        <button
          type="button"
          class="mode-btn"
          :class="{ active: viewMode === 'raw' }"
          @click="viewMode = 'raw'"
        >
          <Eye :size="13" />
          <span>原图</span>
        </button>
      </div>

      <div class="toolbar-right">
        <label class="bbox-toggle">
          <input v-model="showBboxes" type="checkbox" />
          <span>题目框选</span>
        </label>
        <div class="zoom-group">
          <button type="button" class="icon-btn" title="缩小" @click="adjustZoom(-0.15)">
            <ZoomOut :size="14" />
          </button>
          <span class="zoom-val num-tabular">{{ Math.round(zoom * 100) }}%</span>
          <button type="button" class="icon-btn" title="放大" @click="adjustZoom(0.15)">
            <ZoomIn :size="14" />
          </button>
        </div>
      </div>
    </div>

    <div v-if="viewMode === 'compare'" class="curtain-control">
      <span class="curtain-tag">← 原图</span>
      <input v-model.number="splitPercent" type="range" min="5" max="95" class="curtain-slider" />
      <span class="curtain-tag curtain-tag--right">矫正脱敏 →</span>
    </div>

    <div class="stage-viewport">
      <div class="stage-canvas" :style="{ width: `${Math.round(100 * zoom)}%` }">
        <!-- 底层图像 -->
        <img
          :src="viewMode === 'raw' ? page.rawImageUrl : page.processedImageUrl"
          alt="试卷图像"
          class="paper-img"
          draggable="false"
        />

        <!-- 对比模式下叠加原图左侧裁切层 -->
        <div
          v-if="viewMode === 'compare'"
          class="raw-overlay"
          :style="{ clipPath: `inset(0 ${100 - splitPercent}% 0 0)` }"
        >
          <img :src="page.rawImageUrl" alt="原始扫描件" class="paper-img" draggable="false" />
        </div>

        <!-- 对比分割线 -->
        <div
          v-if="viewMode === 'compare'"
          class="split-divider"
          :style="{ left: `${splitPercent}%` }"
        >
          <span class="split-handle">⇔</span>
        </div>

        <!-- 题目 bbox 交互叠加层 -->
        <svg v-if="showBboxes && viewMode !== 'raw'" class="bbox-layer" viewBox="0 0 1000 1000" preserveAspectRatio="none">
          <g
            v-for="q in pageQuestions"
            :key="q.id"
            class="bbox-item"
            @click="emit('selectQuestion', q.id)"
          >
            <rect
              :x="q.bbox.x * 1000"
              :y="q.bbox.y * 1000"
              :width="q.bbox.w * 1000"
              :height="q.bbox.h * 1000"
              rx="6"
              :fill="boxColor(q).fill"
              :stroke="boxColor(q).stroke"
              :stroke-width="q.id === selectedQuestionId ? 3.5 : 2"
              :stroke-dasharray="q.needsReview ? '8 5' : undefined"
            />
            <rect
              :x="q.bbox.x * 1000"
              :y="Math.max(0, q.bbox.y * 1000 - 22)"
              width="58"
              height="20"
              rx="4"
              :fill="boxColor(q).stroke"
            />
            <text
              :x="q.bbox.x * 1000 + 29"
              :y="Math.max(14, q.bbox.y * 1000 - 8)"
              text-anchor="middle"
              font-size="12"
              font-weight="700"
              fill="#FFFFFF"
              font-family="Consolas, monospace"
            >
              Q{{ q.qid }}
            </text>
          </g>
        </svg>
      </div>
    </div>

    <div class="viewer-footer num-tabular">
      <span>第 {{ page.pageNo }} 页 · {{ page.layoutType === 'double_column' ? '双栏布局（X 轴投影检测）' : '单栏布局' }}</span>
      <span>平均 OCR 置信度 {{ (page.avgConfidence * 100).toFixed(1) }}% · 点击任意题框联动右侧解析</span>
    </div>
  </div>
</template>

<style scoped>
.viewer-shell {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  height: 100%;
}

.viewer-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 14px;
  background: var(--bg-surface-muted);
  border-bottom: 1px solid var(--border-hairline);
  flex-wrap: wrap;
}

.mode-group {
  display: inline-flex;
  background: var(--bg-surface-inset);
  padding: 3px;
  border-radius: 8px;
  gap: 2px;
}

.mode-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 9px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  color: var(--ink-secondary);
  background: transparent;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.mode-btn.active {
  background: var(--bg-surface);
  color: var(--brand-indigo);
  box-shadow: 0 1px 3px rgba(24, 34, 48, 0.08);
}

.toolbar-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.bbox-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--ink-secondary);
  cursor: pointer;
  user-select: none;
}

.zoom-group {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 7px;
  padding: 2px 6px;
}

.icon-btn {
  border: none;
  background: transparent;
  color: var(--ink-secondary);
  cursor: pointer;
  padding: 3px;
  display: inline-flex;
  border-radius: 4px;
}
.icon-btn:hover {
  background: var(--bg-surface-inset);
  color: var(--ink-primary);
}

.zoom-val {
  font-size: 11.5px;
  min-width: 36px;
  text-align: center;
  color: var(--ink-primary);
}

.curtain-control {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 12px;
  background: var(--bg-surface-muted);
  border-bottom: 1px solid var(--border-hairline);
  min-width: 0;
}

.curtain-tag {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
  flex-shrink: 0;
}

.curtain-tag--right {
  color: var(--accent-indigo);
  font-weight: 600;
}

.curtain-slider {
  flex: 1 1 80px;
  min-width: 60px;
  width: 100%;
  accent-color: var(--brand-indigo);
  cursor: ew-resize;
}

.stage-viewport {
  flex: 1;
  overflow: auto;
  background: #ECEEF2;
  padding: 16px;
  min-height: 480px;
  max-height: 740px;
}

.stage-canvas {
  position: relative;
  margin: 0 auto;
  background: #FFFFFF;
  box-shadow: 0 8px 26px rgba(24, 34, 48, 0.14);
  border-radius: 4px;
  overflow: hidden;
  transition: width 0.15s ease;
}

.paper-img {
  display: block;
  width: 100%;
  height: auto;
  user-select: none;
}

.raw-overlay {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.split-divider {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 2px;
  background: var(--brand-indigo);
  transform: translateX(-50%);
  pointer-events: none;
}

.split-handle {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--brand-indigo);
  color: #FFFFFF;
  font-size: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 8px rgba(29, 59, 99, 0.35);
}

.bbox-layer {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

.bbox-item {
  cursor: pointer;
}

.viewer-footer {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 14px;
  font-size: 11.5px;
  color: var(--ink-muted);
  background: var(--bg-surface-muted);
  border-top: 1px solid var(--border-hairline);
}
</style>
