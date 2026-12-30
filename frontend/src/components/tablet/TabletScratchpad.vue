<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { Download, Eraser, Grid, PenTool, RotateCcw, Shield, Trash2 } from 'lucide-vue-next'
import { toast } from 'vue-sonner'

interface Stroke {
  color: string
  width: number
  isEraser: boolean
  points: Array<{ x: number; y: number; pressure: number }>
}

const props = defineProps<{
  title?: string
}>()

const INKS = [
  { label: '粉笔白', color: '#f1f5f9' },
  { label: '蓝晒青', color: '#38bdf8' },
  { label: '批改红', color: '#fb7185' }
]

const hostRef = ref<HTMLDivElement | null>(null)
const canvasRef = ref<HTMLCanvasElement | null>(null)

const activeColor = ref('#f1f5f9')
const isEraser = ref(false)
const penOnly = ref(false)
const showGrid = ref(true)
const strokes = ref<Stroke[]>([])
const isDrawing = ref(false)

let activePointerId: number | null = null
let activeStroke: Stroke | null = null
let resizeObserver: ResizeObserver | null = null
let dpr = 1
let logicalW = 0
let logicalH = 0

function redraw() {
  const canvas = canvasRef.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  ctx.save()
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, logicalW, logicalH)

  const list = activeStroke ? [...strokes.value, activeStroke] : strokes.value
  for (const s of list) {
    if (s.points.length < 1) continue
    ctx.lineCap = 'round'
    ctx.lineJoin = 'round'
    if (s.isEraser) {
      ctx.globalCompositeOperation = 'destination-out'
      ctx.strokeStyle = 'rgba(0,0,0,1)'
    } else {
      ctx.globalCompositeOperation = 'source-over'
      ctx.strokeStyle = s.color
    }

    if (s.points.length === 1) {
      const p = s.points[0]
      ctx.beginPath()
      ctx.arc(p.x, p.y, Math.max(1, s.width * p.pressure * 0.5), 0, Math.PI * 2)
      ctx.fillStyle = s.isEraser ? 'rgba(0,0,0,1)' : s.color
      ctx.fill()
      continue
    }

    for (let i = 1; i < s.points.length; i += 1) {
      const prev = s.points[i - 1]
      const curr = s.points[i]
      ctx.beginPath()
      ctx.moveTo(prev.x, prev.y)
      ctx.lineTo(curr.x, curr.y)
      ctx.lineWidth = s.isEraser ? s.width : Math.max(1.2, s.width * (0.55 + curr.pressure * 0.9))
      ctx.stroke()
    }
  }
  ctx.restore()
}

function resizeCanvas() {
  const host = hostRef.value
  const canvas = canvasRef.value
  if (!host || !canvas) return
  const rect = host.getBoundingClientRect()
  if (!rect.width || !rect.height) return
  dpr = Math.min(2, window.devicePixelRatio || 1)
  logicalW = rect.width
  logicalH = rect.height
  canvas.width = Math.round(logicalW * dpr)
  canvas.height = Math.round(logicalH * dpr)
  redraw()
}

function pointFromEvent(e: PointerEvent) {
  const canvas = canvasRef.value
  if (!canvas) return { x: 0, y: 0, pressure: 0.5 }
  const r = canvas.getBoundingClientRect()
  const pressure = e.pointerType === 'pen' && e.pressure > 0 ? e.pressure : 0.55
  return { x: e.clientX - r.left, y: e.clientY - r.top, pressure }
}

function onPointerDown(e: PointerEvent) {
  if (penOnly.value && e.pointerType === 'touch') return
  if (activePointerId !== null) return
  activePointerId = e.pointerId
  isDrawing.value = true
  ;(e.currentTarget as HTMLElement | null)?.setPointerCapture?.(e.pointerId)
  activeStroke = {
    color: activeColor.value,
    width: isEraser.value ? 18 : 2.6,
    isEraser: isEraser.value,
    points: [pointFromEvent(e)]
  }
  redraw()
}

function onPointerMove(e: PointerEvent) {
  if (activePointerId !== e.pointerId || !activeStroke) return
  activeStroke.points.push(pointFromEvent(e))
  redraw()
}

function endStroke(e: PointerEvent) {
  if (activePointerId !== e.pointerId) return
  if (activeStroke && activeStroke.points.length > 0) {
    strokes.value.push(activeStroke)
  }
  activeStroke = null
  activePointerId = null
  isDrawing.value = false
  redraw()
}

function selectInk(color: string) {
  activeColor.value = color
  isEraser.value = false
}

function undo() {
  if (!strokes.value.length) return
  strokes.value.pop()
  redraw()
}

function clearAll() {
  strokes.value = []
  activeStroke = null
  redraw()
}

function exportPng() {
  const canvas = canvasRef.value
  if (!canvas || !strokes.value.length) {
    toast.info('草稿板还是空的，先写几步演算再导出吧')
    return
  }
  const out = document.createElement('canvas')
  out.width = canvas.width
  out.height = canvas.height
  const octx = out.getContext('2d')
  if (!octx) return
  octx.fillStyle = '#0f1b2b'
  octx.fillRect(0, 0, out.width, out.height)
  octx.drawImage(canvas, 0, 0)
  const link = document.createElement('a')
  link.href = out.toDataURL('image/png')
  link.download = `${(props.title || 'scratchpad').replace(/[^\w\u4e00-\u9fa5-]+/g, '_')}.png`
  link.click()
  toast.success('手写草稿已保存为 PNG 图片')
}

onMounted(() => {
  resizeCanvas()
  if (typeof ResizeObserver !== 'undefined' && hostRef.value) {
    resizeObserver = new ResizeObserver(resizeCanvas)
    resizeObserver.observe(hostRef.value)
  }
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  resizeObserver = null
})
</script>

<template>
  <div class="pad-shell">
    <div class="pad-toolbar">
      <div class="pad-group">
        <button
          v-for="ink in INKS"
          :key="ink.color"
          type="button"
          class="ink-dot"
          :class="{ active: !isEraser && activeColor === ink.color }"
          :title="ink.label"
          :style="{ background: ink.color }"
          @click="selectInk(ink.color)"
        />
        <button
          type="button"
          class="pad-tool-btn"
          :class="{ active: isEraser }"
          title="橡皮擦"
          @click="isEraser = !isEraser"
        >
          <Eraser :size="14" />
          <span>橡皮</span>
        </button>
      </div>

      <div class="pad-group">
        <button
          type="button"
          class="pad-tool-btn"
          :class="{ active: penOnly }"
          title="开启后仅响应手写笔 / 鼠标，防止手掌误触"
          @click="penOnly = !penOnly"
        >
          <Shield :size="13" />
          <span>防误触</span>
        </button>
        <button
          type="button"
          class="pad-tool-btn"
          :class="{ active: showGrid }"
          title="切换方格稿纸背景"
          @click="showGrid = !showGrid"
        >
          <Grid :size="14" />
          <span>网格</span>
        </button>
        <button type="button" class="pad-tool-btn" title="撤销上一笔" :disabled="!strokes.length" @click="undo">
          <RotateCcw :size="14" />
          <span>撤销</span>
        </button>
        <button type="button" class="pad-tool-btn" title="清空画布" :disabled="!strokes.length" @click="clearAll">
          <Trash2 :size="14" />
          <span>清空</span>
        </button>
        <button type="button" class="pad-tool-btn pad-tool-btn--save" title="导出草稿图" @click="exportPng">
          <Download :size="14" />
          <span>导出</span>
        </button>
      </div>
    </div>

    <div ref="hostRef" class="pad-stage" :class="{ 'has-grid': showGrid }">
      <div v-if="!strokes.length && !isDrawing" class="pad-placeholder">
        <PenTool :size="18" />
        <span>支持 Apple Pencil / 安卓触控笔压感草稿演算</span>
      </div>
      <canvas
        ref="canvasRef"
        class="pad-canvas"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="endStroke"
        @pointercancel="endStroke"
      />
    </div>
  </div>
</template>

<style scoped>
.pad-shell {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 360px;
  gap: 8px;
}

.pad-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 10px;
  background: rgba(15, 25, 38, 0.9);
  border: 1px solid var(--border-hairline);
}

.pad-group {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.ink-dot {
  width: 24px;
  height: 24px;
  min-width: 24px !important;
  min-height: 24px !important;
  padding: 0;
  flex-shrink: 0;
  aspect-ratio: 1;
  border-radius: 50%;
  border: 2px solid transparent;
  cursor: pointer;
}

.ink-dot.active {
  border-color: #2563eb;
  box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.55);
}

.pad-tool-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 30px;
  padding: 0 8px;
  border-radius: 7px;
  border: 1px solid var(--border-hairline);
  background: rgba(13, 21, 32, 0.78);
  color: var(--ink-muted);
  font-size: 11.5px;
  cursor: pointer;
}

.pad-tool-btn.active {
  border-color: #38bdf8;
  background: rgba(56, 189, 248, 0.16);
  color: #e0f2fe;
}

.pad-tool-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.pad-tool-btn--save {
  color: #2dd4bf;
  border-color: rgba(45, 212, 191, 0.35);
}

.pad-stage {
  position: relative;
  flex: 1;
  min-height: 300px;
  border-radius: 12px;
  border: 1px solid rgba(56, 189, 248, 0.22);
  background-color: #0e1928;
  overflow: hidden;
}

.pad-stage.has-grid {
  background-image:
    linear-gradient(to right, rgba(56, 189, 248, 0.07) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(56, 189, 248, 0.07) 1px, transparent 1px);
  background-size: 24px 24px;
}

.pad-placeholder {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: rgba(148, 163, 184, 0.55);
  font-size: 12.5px;
  pointer-events: none;
}

.pad-canvas {
  width: 100%;
  height: 100%;
  display: block;
  touch-action: none;
  cursor: crosshair;
}
</style>
