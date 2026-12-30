<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { Columns2, Eye, Move, ShieldAlert, ZoomIn, ZoomOut } from 'lucide-vue-next'
import type { DocPageItem, QuestionItem } from '@/types/domain'

const props = defineProps<{
  page: DocPageItem
  questions: QuestionItem[]
  selectedQuestionId: number | null
  loading?: boolean
}>()

const emit = defineEmits<{
  selectQuestion: [id: number]
}>()

type ViewMode = 'compare' | 'processed' | 'raw'
type HandleDir = 'nw' | 'n' | 'ne' | 'e' | 'se' | 's' | 'sw' | 'w'

const viewMode = ref<ViewMode>('compare')
const splitPercent = ref<number>(52)
const showBboxes = ref<boolean>(true)
const editBboxMode = ref<boolean>(false)
const zoom = ref<number>(1)

// A1: Curved Elastic Divider state
const stageRef = ref<HTMLElement | null>(null)
const draggingSplit = ref(false)
const curveBend = ref(0) // -46..+46 SVG units
let lastSplitX = 0
let lastVelocity = 0
let bendRaf = 0

// A3: Local bbox override for interactive 8-handle resizing
const bboxOverrides = reactive<Record<number, { x: number; y: number; w: number; h: number }>>({})
const resizingState = ref<{
  qid: number
  dir: HandleDir
  startX: number
  startY: number
  orig: { x: number; y: number; w: number; h: number }
} | null>(null)

const pageQuestions = computed(() => props.questions.filter((q) => q.pageNo === props.page.pageNo))

/* 真实上传页的图片要等带鉴权的 blob 到位；未到位时宁可显示占位，也不能拿演示卷顶替，
   否则题框会画在另一张卷子上（这也是"框错了"的根因）。 */
const compareAvailable = computed(() => Boolean(props.page.rawImageUrl && props.page.processedImageUrl))
const effectiveView = computed<ViewMode>(() =>
  viewMode.value === 'compare' && !compareAvailable.value ? 'raw' : viewMode.value
)
const activeSrc = computed(() =>
  effectiveView.value === 'raw' ? props.page.rawImageUrl : props.page.processedImageUrl
)
const imageBroken = ref(false)
const showImage = computed(() => Boolean(activeSrc.value) && !imageBroken.value)
const isAwaitingImage = computed(() =>
  Boolean(props.loading) && !activeSrc.value && Boolean(props.page.serverRawPath || props.page.serverProcessedPath)
)
watch(activeSrc, () => {
  imageBroken.value = false
})

function getBox(q: QuestionItem) {
  return bboxOverrides[q.id] || q.bbox
}

const selectedQuestionObj = computed(
  () => pageQuestions.value.find((q) => q.id === props.selectedQuestionId) || null
)

// A1: Dynamic quadratic Bezier curve path for the elastic compare divider
const dividerCurvePath = computed(() => {
  const x = splitPercent.value * 10 // 0..1000
  const ctrlX = Math.max(0, Math.min(1000, x + curveBend.value))
  return `M ${x} 0 Q ${ctrlX} 500 ${x} 1000`
})

const handleCenterX = computed(() => {
  const x = splitPercent.value * 10
  return (x + curveBend.value * 0.5) / 10
})

function relaxBend() {
  if (Math.abs(curveBend.value) < 0.35 && !draggingSplit.value) {
    curveBend.value = 0
    return
  }
  curveBend.value *= 0.84
  bendRaf = window.requestAnimationFrame(relaxBend)
}

function startSplitDrag(e: PointerEvent) {
  if (viewMode.value !== 'compare') return
  draggingSplit.value = true
  lastSplitX = e.clientX
  lastVelocity = 0
  window.cancelAnimationFrame(bendRaf)
  window.addEventListener('pointermove', onSplitMove)
  window.addEventListener('pointerup', onSplitUp)
  window.addEventListener('pointercancel', onSplitUp)
}

function onSplitMove(e: PointerEvent) {
  if (!draggingSplit.value || !stageRef.value) return
  const rect = stageRef.value.getBoundingClientRect()
  const pct = Math.max(4, Math.min(96, ((e.clientX - rect.left) / rect.width) * 100))
  const dx = e.clientX - lastSplitX
  lastSplitX = e.clientX
  lastVelocity = dx
  splitPercent.value = Number(pct.toFixed(2))
  curveBend.value = Math.max(-52, Math.min(52, dx * 2.4))
}

function onSplitUp() {
  draggingSplit.value = false
  window.removeEventListener('pointermove', onSplitMove)
  window.removeEventListener('pointerup', onSplitUp)
  window.removeEventListener('pointercancel', onSplitUp)
  // Flick gesture snaps smoothly toward edge
  if (Math.abs(lastVelocity) > 18) {
    splitPercent.value = lastVelocity > 0 ? 92 : 8
  }
  bendRaf = window.requestAnimationFrame(relaxBend)
}

// A3: 8 directional handles for selected bbox
const handleSpecs: Array<{ dir: HandleDir; cursor: string; fx: number; fy: number }> = [
  { dir: 'nw', cursor: 'nwse-resize', fx: 0, fy: 0 },
  { dir: 'n', cursor: 'ns-resize', fx: 0.5, fy: 0 },
  { dir: 'ne', cursor: 'nesw-resize', fx: 1, fy: 0 },
  { dir: 'e', cursor: 'ew-resize', fx: 1, fy: 0.5 },
  { dir: 'se', cursor: 'nwse-resize', fx: 1, fy: 1 },
  { dir: 's', cursor: 'ns-resize', fx: 0.5, fy: 1 },
  { dir: 'sw', cursor: 'nesw-resize', fx: 0, fy: 1 },
  { dir: 'w', cursor: 'ew-resize', fx: 0, fy: 0.5 }
]

function startResizeBbox(q: QuestionItem, dir: HandleDir, e: PointerEvent) {
  e.stopPropagation()
  const cur = getBox(q)
  resizingState.value = {
    qid: q.id,
    dir,
    startX: e.clientX,
    startY: e.clientY,
    orig: { ...cur }
  }
  window.addEventListener('pointermove', onResizeMove)
  window.addEventListener('pointerup', onResizeUp)
  window.addEventListener('pointercancel', onResizeUp)
}

function onResizeMove(e: PointerEvent) {
  const st = resizingState.value
  if (!st || !stageRef.value) return
  const rect = stageRef.value.getBoundingClientRect()
  const dx = (e.clientX - st.startX) / rect.width
  const dy = (e.clientY - st.startY) / rect.height
  let { x, y, w, h } = st.orig
  const minSize = 0.05

  if (st.dir.includes('e')) w = Math.max(minSize, Math.min(1 - x, w + dx))
  if (st.dir.includes('s')) h = Math.max(minSize, Math.min(1 - y, h + dy))
  if (st.dir.includes('w')) {
    const nx = Math.max(0, Math.min(x + w - minSize, x + dx))
    w = w + (x - nx)
    x = nx
  }
  if (st.dir.includes('n')) {
    const ny = Math.max(0, Math.min(y + h - minSize, y + dy))
    h = h + (y - ny)
    y = ny
  }

  bboxOverrides[st.qid] = {
    x: Number(x.toFixed(4)),
    y: Number(y.toFixed(4)),
    w: Number(w.toFixed(4)),
    h: Number(h.toFixed(4))
  }
}

function onResizeUp() {
  resizingState.value = null
  window.removeEventListener('pointermove', onResizeMove)
  window.removeEventListener('pointerup', onResizeUp)
  window.removeEventListener('pointercancel', onResizeUp)
}

const selectedBoxCoords = computed(() => {
  const q = selectedQuestionObj.value
  if (!q) return null
  const b = getBox(q)
  return {
    x: Math.round(b.x * 1000),
    y: Math.round(b.y * 1000),
    w: Math.round(b.w * 1000),
    h: Math.round(b.h * 1000)
  }
})

function selectedReticlePath(q: QuestionItem): string {
  const b = getBox(q)
  const x1 = b.x * 1000 - 4
  const y1 = b.y * 1000 - 4
  const x2 = (b.x + b.w) * 1000 + 4
  const y2 = (b.y + b.h) * 1000 + 4
  const arm = 18
  return [
    `M ${x1} ${y1 + arm} L ${x1} ${y1} L ${x1 + arm} ${y1}`,
    `M ${x2 - arm} ${y1} L ${x2} ${y1} L ${x2} ${y1 + arm}`,
    `M ${x1} ${y2 - arm} L ${x1} ${y2} L ${x1 + arm} ${y2}`,
    `M ${x2 - arm} ${y2} L ${x2} ${y2} L ${x2} ${y2 - arm}`
  ].join(' ')
}

function boxColor(q: QuestionItem): { stroke: string; fill: string } {
  if (q.markType === 'wrong') {
    return {
      stroke: '#F43F5E',
      fill: q.id === props.selectedQuestionId ? 'rgba(244, 63, 94, 0.18)' : 'rgba(244, 63, 94, 0.1)'
    }
  }
  if (q.id === props.selectedQuestionId) {
    return { stroke: '#38BDF8', fill: 'rgba(56, 189, 248, 0.16)' }
  }
  if (q.needsReview) {
    return { stroke: '#F5B731', fill: 'rgba(245, 183, 49, 0.13)' }
  }
  if (q.markType === 'half') {
    return { stroke: '#F5B731', fill: 'rgba(245, 183, 49, 0.1)' }
  }
  return { stroke: '#2DD4BF', fill: 'rgba(45, 212, 191, 0.08)' }
}

function adjustZoom(delta: number) {
  zoom.value = Number(Math.min(1.6, Math.max(0.8, zoom.value + delta)).toFixed(2))
}

onBeforeUnmount(() => {
  window.cancelAnimationFrame(bendRaf)
  window.removeEventListener('pointermove', onSplitMove)
  window.removeEventListener('pointerup', onSplitUp)
  window.removeEventListener('pointercancel', onSplitUp)
  window.removeEventListener('pointermove', onResizeMove)
  window.removeEventListener('pointerup', onResizeUp)
  window.removeEventListener('pointercancel', onResizeUp)
})
</script>

<template>
  <div class="viewer-shell paper-card optical-frame">
    <div class="viewer-toolbar">
      <div class="mode-group">
        <button
          type="button"
          class="mode-btn"
          :class="{ active: effectiveView === 'compare' }"
          :title="compareAvailable ? '左右卷帘对比原图与矫正脱敏图' : '本页暂无脱敏副本，先看原图'"
          @click="viewMode = 'compare'"
        >
          <Columns2 :size="13" />
          <span>弹性卷帘</span>
        </button>
        <button
          type="button"
          class="mode-btn"
          :class="{ active: effectiveView === 'processed' }"
          @click="viewMode = 'processed'"
        >
          <ShieldAlert :size="13" />
          <span>矫正图</span>
        </button>
        <button
          type="button"
          class="mode-btn"
          :class="{ active: effectiveView === 'raw' }"
          @click="viewMode = 'raw'"
        >
          <Eye :size="13" />
          <span>原图</span>
        </button>
      </div>

      <div class="toolbar-right">
        <button
          type="button"
          class="bbox-edit-btn"
          :class="{ active: editBboxMode }"
          title="启用 8 向手柄微调选中题目的识别框"
          @click="editBboxMode = !editBboxMode; if (editBboxMode) showBboxes = true"
        >
          <Move :size="12" />
          <span>{{ editBboxMode ? '微调中' : '微调题框' }}</span>
        </button>
        <label class="bbox-toggle">
          <input v-model="showBboxes" type="checkbox" />
          <span>题框</span>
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

    <div class="specimen-bar num-tabular">
      <template v-if="selectedQuestionObj && selectedBoxCoords">
        <span
          :class="selectedQuestionObj.markType === 'wrong' ? 'red-stamp' : 'spec-qid'"
        >
          Q{{ selectedQuestionObj.qid }}
        </span>
        <span class="spec-meta">
          第 {{ page.pageNo }} 页 · 区域 [{{ selectedBoxCoords.x }}, {{ selectedBoxCoords.y }}, {{ selectedBoxCoords.w }}×{{ selectedBoxCoords.h }}]
        </span>
        <span class="spec-conf">OCR {{ (selectedQuestionObj.ocrConfidence * 100).toFixed(0) }}%</span>
      </template>
      <template v-else>
        <span class="telemetry-tag">第 {{ page.pageNo }} 页 · 共 {{ pageQuestions.length }} 题 · 点击任意题框联动归因</span>
      </template>
      <button v-if="zoom !== 1" type="button" class="spec-reset" @click="zoom = 1">
        重置 100%
      </button>
    </div>

    <div v-if="viewMode === 'compare' && compareAvailable" class="curtain-control">
      <span class="curtain-tag">← 原图</span>
      <input v-model.number="splitPercent" type="range" min="4" max="96" class="curtain-slider" />
      <span class="curtain-tag curtain-tag--right">矫正脱敏 →</span>
    </div>

    <div class="stage-viewport">
      <div ref="stageRef" class="stage-canvas" :style="{ width: `${Math.round(100 * zoom)}%` }">
        <!-- 底层图像：真实页图未就绪时显示占位，绝不用演示卷冒充 -->
        <img
          v-if="showImage"
          :src="activeSrc"
          alt="试卷图像"
          class="paper-img"
          draggable="false"
          @error="imageBroken = true"
          @load="imageBroken = false"
        />
        <div v-else-if="isAwaitingImage" class="paper-missing paper-loading">
          <strong>正在加载原卷扫描图…</strong>
          <span>正在拉取带鉴权的试卷图像与矫正脱敏层，请稍候</span>
        </div>
        <div v-else class="paper-missing">
          <strong>该页扫描图暂不可用</strong>
          <span>图像尚未生成或加载失败，题框已隐藏，避免框到别的位置</span>
        </div>

        <!-- 对比模式下叠加原图左侧裁切层 -->
        <div
          v-if="effectiveView === 'compare'"
          class="raw-overlay"
          :style="{ clipPath: `inset(0 ${100 - splitPercent}% 0 0)` }"
        >
          <img :src="page.rawImageUrl" alt="原始扫描件" class="paper-img" draggable="false" />
        </div>

        <!-- A1: 弹性弯曲分割线（随拖动速度自然弯曲，轻甩吸附边缘） -->
        <svg
          v-if="effectiveView === 'compare'"
          class="elastic-divider-svg"
          viewBox="0 0 1000 1000"
          preserveAspectRatio="none"
        >
          <path
            :d="dividerCurvePath"
            fill="none"
            stroke="rgba(75, 163, 227, 0.92)"
            stroke-width="3.2"
            filter="drop-shadow(0 0 6px rgba(75, 163, 227, 0.75))"
          />
        </svg>

        <div
          v-if="effectiveView === 'compare'"
          class="split-handle-hit"
          :class="{ 'is-dragging': draggingSplit }"
          :style="{ left: `${handleCenterX}%` }"
          title="拖动对比（轻甩可滑向边缘）"
          @pointerdown="startSplitDrag"
        >
          <span class="split-handle">⇔</span>
        </div>

        <!-- 题目 bbox 交互叠加层 + A3 8向微调手柄与尺寸胶囊 -->
        <svg v-if="showBboxes && effectiveView !== 'raw' && showImage" class="bbox-layer" viewBox="0 0 1000 1000" preserveAspectRatio="none">
          <!-- 对齐辅助线（微调时显示） -->
          <g v-if="resizingState && selectedQuestionObj" class="align-guides">
            <line
              :x1="getBox(selectedQuestionObj).x * 1000"
              y1="0"
              :x2="getBox(selectedQuestionObj).x * 1000"
              y2="1000"
              stroke="rgba(94, 234, 212, 0.55)"
              stroke-width="1.2"
              stroke-dasharray="5 5"
            />
            <line
              x1="0"
              :y1="getBox(selectedQuestionObj).y * 1000"
              x2="1000"
              :y2="getBox(selectedQuestionObj).y * 1000"
              stroke="rgba(94, 234, 212, 0.55)"
              stroke-width="1.2"
              stroke-dasharray="5 5"
            />
          </g>

          <g
            v-for="q in pageQuestions"
            :key="q.id"
            class="bbox-item"
            :data-spark="q.markType === 'wrong' ? 'vermilion' : undefined"
            @click="emit('selectQuestion', q.id)"
          >
            <path
              v-if="q.id === selectedQuestionId"
              :d="selectedReticlePath(q)"
              fill="none"
              :stroke="q.markType === 'wrong' ? '#F43F5E' : '#38BDF8'"
              stroke-width="3.2"
              stroke-linecap="square"
            />
            <rect
              :x="getBox(q).x * 1000"
              :y="getBox(q).y * 1000"
              :width="getBox(q).w * 1000"
              :height="getBox(q).h * 1000"
              rx="6"
              :fill="boxColor(q).fill"
              :stroke="boxColor(q).stroke"
              :stroke-width="q.id === selectedQuestionId ? 3.5 : 2"
              :stroke-dasharray="q.needsReview ? '8 5' : undefined"
            />
            <rect
              :x="getBox(q).x * 1000"
              :y="Math.max(0, getBox(q).y * 1000 - 22)"
              width="58"
              height="20"
              rx="4"
              :fill="boxColor(q).stroke"
            />
            <text
              :x="getBox(q).x * 1000 + 29"
              :y="Math.max(14, getBox(q).y * 1000 - 8)"
              text-anchor="middle"
              font-size="12"
              font-weight="700"
              fill="#FFFFFF"
              font-family="Consolas, monospace"
            >
              Q{{ q.qid }}
            </text>

            <!-- A3: 8-direction handles + live dimension capsule -->
            <g v-if="editBboxMode && q.id === selectedQuestionId">
              <rect
                :x="(getBox(q).x + getBox(q).w) * 1000 - 118"
                :y="Math.max(2, getBox(q).y * 1000 - 22)"
                width="118"
                height="20"
                rx="10"
                fill="rgba(15, 25, 39, 0.92)"
                stroke="#4BA3E3"
                stroke-width="1.2"
              />
              <text
                :x="(getBox(q).x + getBox(q).w) * 1000 - 59"
                :y="Math.max(15, getBox(q).y * 1000 - 8)"
                text-anchor="middle"
                font-size="11"
                font-weight="600"
                fill="#DDF2FF"
                font-family="Consolas, monospace"
              >
                {{ Math.round(getBox(q).w * 100) }}% × {{ Math.round(getBox(q).h * 100) }}%
              </text>
              <circle
                v-for="h in handleSpecs"
                :key="h.dir"
                :cx="(getBox(q).x + getBox(q).w * h.fx) * 1000"
                :cy="(getBox(q).y + getBox(q).h * h.fy) * 1000"
                r="7.5"
                fill="#0F1B2B"
                stroke="#64C4FF"
                stroke-width="2.4"
                :style="{ cursor: h.cursor }"
                @pointerdown="startResizeBbox(q, h.dir, $event)"
              />
            </g>
          </g>
        </svg>
      </div>
    </div>

    <div class="viewer-footer num-tabular">
      <span>第 {{ page.pageNo }} 页 · {{ page.layoutType === 'double_column' ? '双栏布局（X 轴投影检测）' : '单栏布局' }}</span>
      <span>平均 OCR 置信度 {{ (page.avgConfidence * 100).toFixed(1) }}% · {{ editBboxMode ? '拖动 8 向蓝点可实时微调题框' : '拖动卷帘对比 · 点击题框联动解析' }}</span>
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
  box-shadow: 0 1px 3px rgba(24, 34, 48, 0.25);
}

.toolbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.bbox-edit-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 9px;
  border-radius: 7px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-secondary);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.18s ease;
}

.bbox-edit-btn:hover,
.bbox-edit-btn.active {
  border-color: rgba(75, 163, 227, 0.7);
  background: rgba(75, 163, 227, 0.16);
  color: #e6f4ff;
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
  white-space: nowrap;
  flex-shrink: 0;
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

.specimen-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 6px 14px;
  background: rgba(14, 23, 34, 0.85);
  border-bottom: 1px solid var(--border-hairline);
  font-family: var(--font-mono);
  font-size: 11px;
}

.spec-qid {
  padding: 1px 7px;
  border-radius: 3px;
  background: rgba(56, 189, 248, 0.16);
  border: 1px solid rgba(56, 189, 248, 0.45);
  color: #7dd3fc;
  font-weight: 700;
}

.spec-meta {
  color: var(--ink-secondary);
}

.spec-conf {
  color: #5eead4;
  margin-left: auto;
}

.spec-reset {
  padding: 1px 7px;
  border-radius: 4px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-secondary);
  font-family: var(--font-sans);
  font-size: 10.5px;
  cursor: pointer;
}

.spec-reset:hover {
  border-color: #38bdf8;
  color: #ffffff;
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
  color: var(--brand-indigo);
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
  background: #131d2a;
  padding: 16px;
  min-height: 360px;
}

.stage-canvas {
  position: relative;
  margin: 0 auto;
  background: #ffffff;
  box-shadow: 0 8px 26px rgba(10, 17, 27, 0.35);
  border-radius: 6px;
  overflow: hidden;
  transition: width 0.15s ease;
}

.paper-img {
  display: block;
  width: 100%;
  height: auto;
  user-select: none;
}

/* 真实页图缺失时的占位：保持 A4 比例，避免画布塌陷，也避免把题框画到错误底图上 */
.paper-missing {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  aspect-ratio: 1000 / 1414;
  padding: 24px;
  background: var(--bg-surface-muted, #1b2838);
  color: var(--ink-muted, #93acc6);
  text-align: center;
}

.paper-missing strong {
  font-size: 13px;
  color: var(--ink-secondary, #c7d8ea);
}

.paper-missing span {
  font-size: 11.5px;
  line-height: 1.6;
  max-width: 300px;
}

.raw-overlay {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.elastic-divider-svg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 4;
}

.split-handle-hit {
  position: absolute;
  top: 50%;
  transform: translate(-50%, -50%);
  width: 36px;
  height: 54px;
  display: grid;
  place-items: center;
  cursor: ew-resize;
  z-index: 6;
  /* 对比分割线只吃横向拖动；纵向手势留给页面滚动 */
  touch-action: pan-y;
}

.split-handle {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: linear-gradient(135deg, #4ba3e3, #3da599);
  color: #ffffff;
  font-size: 12px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 0 0 3px rgba(14, 24, 37, 0.55), 0 4px 14px rgba(75, 163, 227, 0.45);
  transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1);
}

.split-handle-hit:hover .split-handle,
.split-handle-hit.is-dragging .split-handle {
  transform: scale(1.16);
}

.bbox-layer {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  z-index: 3;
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
