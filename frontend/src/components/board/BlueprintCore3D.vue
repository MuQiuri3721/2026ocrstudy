<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { reduceMotion, useScrollResume } from '@/composables/useMotion'

export interface BlueprintNode {
  id: string
  label: string
  value: number // 0..100
  kind: 'weak' | 'chapter'
  sub?: string
  badge?: string
}

const props = withDefaults(
  defineProps<{
    mastery: number
    nodes: BlueprintNode[]
    active?: boolean
    borderless?: boolean
  }>(),
  { active: true, borderless: false }
)

const emit = defineEmits<{
  (e: 'select', node: BlueprintNode): void
}>()

const wrapRef = ref<HTMLElement | null>(null)
const canvasRef = ref<HTMLCanvasElement | null>(null)

const width = ref(240)
const height = ref(220)
let dpr = 1

let rotX = 0.34
let rotY = -0.45
let velX = 0
let velY = 0
let dragging = false
let pointerDownPos = { x: 0, y: 0 }
let lastPointerPos = { x: 0, y: 0 }
let dragDistance = 0
let pointerLocal = { x: -999, y: -999, inside: false }

const hovered = ref<{
  node: BlueprintNode
  x: number
  y: number
  isPlaceholder: boolean
} | null>(null)

const angleHud = ref({ theta: -26, phi: 19 })

interface Vec3 {
  x: number
  y: number
  z: number
}

// 12 golden-ratio vertices of an icosahedron
const PHI = (1 + Math.sqrt(5)) / 2
const RAW_VERTS: Vec3[] = [
  [-1, PHI, 0],
  [1, PHI, 0],
  [-1, -PHI, 0],
  [1, -PHI, 0],
  [0, -1, PHI],
  [0, 1, PHI],
  [0, -1, -PHI],
  [0, 1, -PHI],
  [PHI, 0, -1],
  [PHI, 0, 1],
  [-PHI, 0, -1],
  [-PHI, 0, 1]
].map(([x, y, z]) => {
  const len = Math.hypot(x, y, z)
  return { x: x / len, y: y / len, z: z / len }
})

const ICO_EDGES: Array<[number, number]> = []
for (let i = 0; i < RAW_VERTS.length; i += 1) {
  for (let j = i + 1; j < RAW_VERTS.length; j += 1) {
    const a = RAW_VERTS[i]
    const b = RAW_VERTS[j]
    const dist = Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z)
    if (dist < 1.15) ICO_EDGES.push([i, j])
  }
}

const displayNodes = computed<Array<BlueprintNode & { isPlaceholder: boolean; pos: Vec3 }>>(() => {
  // 没有真实学情数据时不再渲染「标定占位节点」——空账号必须显示空，
  // 否则 6 个假点位会让新用户误以为已经有 6 个知识节点。
  const items: Array<BlueprintNode & { isPlaceholder: boolean }> = props.nodes
    .slice(0, 12)
    .map((n) => ({ ...n, isPlaceholder: false }))

  const n = items.length
  const goldenAngle = Math.PI * (3 - Math.sqrt(5))
  return items.map((item, idx) => {
    const y = n === 1 ? 0 : 1 - (idx / (n - 1)) * 2
    const radiusAtY = Math.sqrt(Math.max(0, 1 - y * y))
    const theta = goldenAngle * idx
    const r = item.kind === 'weak' ? 1.2 : 1.06
    return {
      ...item,
      pos: {
        x: Math.cos(theta) * radiusAtY * r,
        y: y * r,
        z: Math.sin(theta) * radiusAtY * r
      }
    }
  })
})

function projectPoint(v: Vec3, cx: number, cy: number, scale: number) {
  const cosY = Math.cos(rotY)
  const sinY = Math.sin(rotY)
  const cosX = Math.cos(rotX)
  const sinX = Math.sin(rotX)

  const x1 = v.x * cosY - v.z * sinY
  const z1 = v.x * sinY + v.z * cosY
  const y2 = v.y * cosX - z1 * sinX
  const z2 = v.y * sinX + z1 * cosX

  const fov = 3.4
  const factor = fov / (fov + z2 * 0.85)
  return {
    sx: cx + x1 * scale * factor,
    sy: cy + y2 * scale * factor,
    z: z2,
    depth: Math.max(0, Math.min(1, (1.25 - z2) / 2.5))
  }
}

function nodeColor(node: BlueprintNode) {
  if (node.kind === 'weak' || node.value < 50) return '#F43F5E'
  if (node.value < 70) return '#F5B731'
  return node.value >= 82 ? '#2DD4BF' : '#38BDF8'
}

let rafId = 0
let lastTs = 0
let lastDrawTs = 0
const IDLE_FRAME_MS = 33
let ro: ResizeObserver | null = null
let roRaf = 0

function syncCanvasSize() {
  const wrap = wrapRef.value
  const canvas = canvasRef.value
  if (!wrap || !canvas) return
  const rect = wrap.getBoundingClientRect()
  if (rect.width <= 0 || rect.height <= 0) return
  dpr = Math.min(2, window.devicePixelRatio || 1)
  const nextW = Math.round(rect.width * dpr)
  const nextH = Math.round(rect.height * dpr)
  // 尺寸没变化时不写 canvas.width/height：写入会清空画布并触发一次布局，
  // 在 ResizeObserver 回调里同步写会喂出 "loop completed with undelivered notifications"
  if (canvas.width === nextW && canvas.height === nextH && width.value === rect.width && height.value === rect.height) {
    return
  }
  width.value = rect.width
  height.value = rect.height
  canvas.width = nextW
  canvas.height = nextH
}

function drawScene(now: number) {
  const canvas = canvasRef.value
  const ctx = canvas?.getContext('2d')
  if (!canvas || !ctx) return

  const w = width.value
  const h = height.value
  const cx = w * 0.5
  const cy = h * 0.5
  const scale = Math.min(w, h) * 0.31

  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, w, h)

  // Subtle radial core aura
  const aura = ctx.createRadialGradient(cx, cy, scale * 0.1, cx, cy, scale * 1.45)
  aura.addColorStop(0, 'rgba(56, 189, 248, 0.14)')
  aura.addColorStop(0.55, 'rgba(47, 148, 234, 0.04)')
  aura.addColorStop(1, 'transparent')
  ctx.fillStyle = aura
  ctx.fillRect(0, 0, w, h)

  // Draw two tilted orbital blueprint rings
  const ringSteps = 60
  for (let ringIdx = 0; ringIdx < 2; ringIdx += 1) {
    const r = ringIdx === 0 ? 1.28 : 1.12
    const tilt = ringIdx === 0 ? 0.28 : -0.62
    ctx.beginPath()
    for (let s = 0; s <= ringSteps; s += 1) {
      const a = (s / ringSteps) * Math.PI * 2
      const vx = Math.cos(a) * r
      const vy = Math.sin(a) * Math.sin(tilt) * r
      const vz = Math.sin(a) * Math.cos(tilt) * r
      const pt = projectPoint({ x: vx, y: vy, z: vz }, cx, cy, scale)
      if (s === 0) ctx.moveTo(pt.sx, pt.sy)
      else ctx.lineTo(pt.sx, pt.sy)
    }
    ctx.strokeStyle = ringIdx === 0 ? 'rgba(56, 189, 248, 0.18)' : 'rgba(45, 212, 191, 0.13)'
    ctx.lineWidth = 1
    ctx.setLineDash(ringIdx === 0 ? [3, 4] : [2, 5])
    ctx.stroke()
    ctx.setLineDash([])
  }

  // Project icosahedron vertices & draw wireframe edges
  const projVerts = RAW_VERTS.map((v) => projectPoint(v, cx, cy, scale))
  for (const [ia, ib] of ICO_EDGES) {
    const a = projVerts[ia]
    const b = projVerts[ib]
    const avgDepth = (a.depth + b.depth) * 0.5
    ctx.beginPath()
    ctx.moveTo(a.sx, a.sy)
    ctx.lineTo(b.sx, b.sy)
    ctx.strokeStyle = `rgba(56, 189, 248, ${(0.08 + avgDepth * 0.24).toFixed(3)})`
    ctx.lineWidth = 0.8 + avgDepth * 0.55
    ctx.stroke()
  }

  // Project data nodes and sort back-to-front
  const projectedNodes = displayNodes.value
    .map((node) => {
      const pt = projectPoint(node.pos, cx, cy, scale)
      return { node, ...pt }
    })
    .sort((a, b) => b.z - a.z)

  // Draw faint spoke from center to weak nodes
  for (const item of projectedNodes) {
    if (item.node.kind === 'weak') {
      ctx.beginPath()
      ctx.moveTo(cx, cy)
      ctx.lineTo(item.sx, item.sy)
      ctx.strokeStyle = `rgba(244, 63, 94, ${(0.1 + item.depth * 0.22).toFixed(3)})`
      ctx.lineWidth = 0.9
      ctx.stroke()
    }
  }

  // Hit-test pointer against projected nodes (prefer frontmost)
  let hit: (typeof projectedNodes)[number] | null = null
  if (pointerLocal.inside) {
    let bestDist = 22
    for (let i = projectedNodes.length - 1; i >= 0; i -= 1) {
      const cand = projectedNodes[i]
      const dist = Math.hypot(pointerLocal.x - cand.sx, pointerLocal.y - cand.sy)
      if (dist < bestDist) {
        bestDist = dist
        hit = cand
      }
    }
  }

  const pulse = (Math.sin(now * 0.004) + 1) * 0.5

  for (const item of projectedNodes) {
    const color = nodeColor(item.node)
    const isHit = hit?.node.id === item.node.id
    const baseR = item.node.kind === 'weak' ? 4.4 : 3.4
    const r = (baseR + item.depth * 2.2) * (isHit ? 1.35 : 1)
    const alpha = item.node.isPlaceholder ? 0.35 + item.depth * 0.3 : 0.45 + item.depth * 0.55

    ctx.save()
    ctx.globalAlpha = alpha

    // Pulsing reticle for weak nodes
    if (item.node.kind === 'weak' && !item.node.isPlaceholder) {
      ctx.beginPath()
      ctx.arc(item.sx, item.sy, r + 3.5 + pulse * 3.2, 0, Math.PI * 2)
      ctx.strokeStyle = 'rgba(244, 63, 94, 0.42)'
      ctx.lineWidth = 1
      ctx.stroke()
    }

    // Soft halo
    ctx.beginPath()
    ctx.arc(item.sx, item.sy, r + 2.8, 0, Math.PI * 2)
    ctx.fillStyle = item.node.kind === 'weak' ? 'rgba(244, 63, 94, 0.16)' : 'rgba(56, 189, 248, 0.14)'
    ctx.fill()

    // Core dot
    ctx.beginPath()
    ctx.arc(item.sx, item.sy, r, 0, Math.PI * 2)
    ctx.fillStyle = color
    ctx.fill()
    ctx.lineWidth = 1
    ctx.strokeStyle = '#0E1722'
    ctx.stroke()

    // Targeting L-bracket around hovered node
    if (isHit) {
      const box = r + 6
      const arm = 4.5
      ctx.globalAlpha = 1
      ctx.strokeStyle = color
      ctx.lineWidth = 1.4
      ctx.beginPath()
      // top-left
      ctx.moveTo(item.sx - box, item.sy - box + arm)
      ctx.lineTo(item.sx - box, item.sy - box)
      ctx.lineTo(item.sx - box + arm, item.sy - box)
      // top-right
      ctx.moveTo(item.sx + box - arm, item.sy - box)
      ctx.lineTo(item.sx + box, item.sy - box)
      ctx.lineTo(item.sx + box, item.sy - box + arm)
      // bottom-left
      ctx.moveTo(item.sx - box, item.sy + box - arm)
      ctx.lineTo(item.sx - box, item.sy + box)
      ctx.lineTo(item.sx - box + arm, item.sy + box)
      // bottom-right
      ctx.moveTo(item.sx + box - arm, item.sy + box)
      ctx.lineTo(item.sx + box, item.sy + box)
      ctx.lineTo(item.sx + box, item.sy + box - arm)
      ctx.stroke()
    }

    ctx.restore()
  }

  hovered.value = hit
    ? {
        node: hit.node,
        x: Math.max(76, Math.min(w - 76, hit.sx)),
        y: Math.max(46, hit.sy - 14),
        isPlaceholder: hit.node.isPlaceholder
      }
    : null
}

function shouldRunLoop() {
  if (!props.active) return false
  if (reduceMotion()) return false
  if (typeof document !== 'undefined') {
    if (document.hidden) return false
    if (document.documentElement.classList.contains('is-scrolling')) return false
  }
  return true
}

function tick(now: number) {
  // 静置态只是慢速自转，30fps 与 60fps 肉眼无差；拖拽/悬停时才跑满帧
  if (!dragging && !hovered.value && lastDrawTs && now - lastDrawTs < IDLE_FRAME_MS) {
    rafId = window.requestAnimationFrame(tick)
    return
  }
  lastDrawTs = now

  const dt = lastTs ? Math.min(0.05, (now - lastTs) / 1000) : 0.016
  lastTs = now

  if (!dragging) {
    const speedFactor = hovered.value ? 0.14 : 1
    rotY += (0.28 * speedFactor) * dt + velY
    rotX += velX
    velX *= 0.92
    velY *= 0.92
  }

  angleHud.value = {
    theta: Math.round(((rotY * 180) / Math.PI) % 360),
    phi: Math.round(Math.max(-90, Math.min(90, (rotX * 180) / Math.PI)))
  }

  drawScene(now)

  if (shouldRunLoop()) {
    rafId = window.requestAnimationFrame(tick)
  } else {
    rafId = 0
  }
}

function ensureLoop() {
  if (reduceMotion()) {
    drawScene(performance.now())
    return
  }
  if (!rafId && shouldRunLoop()) {
    lastTs = 0
    lastDrawTs = 0
    rafId = window.requestAnimationFrame(tick)
  }
}

// 滚动期间帧循环会主动停摆，停滚后把它叫醒，否则星核会停在最后一帧
useScrollResume(ensureLoop)

function onPointerDown(e: PointerEvent) {
  dragging = true
  dragDistance = 0
  pointerDownPos = { x: e.clientX, y: e.clientY }
  lastPointerPos = { x: e.clientX, y: e.clientY }
  velX = 0
  velY = 0
  ;(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId)
}

function onPointerMove(e: PointerEvent) {
  const rect = wrapRef.value?.getBoundingClientRect()
  if (rect) {
    pointerLocal = {
      x: e.clientX - rect.left,
      y: e.clientY - rect.top,
      inside: true
    }
  }
  if (dragging) {
    const dx = e.clientX - lastPointerPos.x
    const dy = e.clientY - lastPointerPos.y
    lastPointerPos = { x: e.clientX, y: e.clientY }
    dragDistance = Math.hypot(e.clientX - pointerDownPos.x, e.clientY - pointerDownPos.y)
    rotY += dx * 0.011
    rotX = Math.max(-1.25, Math.min(1.25, rotX + dy * 0.009))
    velY = dx * 0.0022
    velX = dy * 0.0018
    if (reduceMotion()) {
      drawScene(performance.now())
    }
  } else if (reduceMotion()) {
    drawScene(performance.now())
  }
}

function onPointerUp() {
  if (!dragging) return
  dragging = false
  if (dragDistance < 6 && hovered.value && !hovered.value.isPlaceholder) {
    emit('select', hovered.value.node)
  }
  ensureLoop()
}

function onPointerLeave() {
  pointerLocal.inside = false
  hovered.value = null
  if (reduceMotion()) drawScene(performance.now())
}

function onVisibilityChange() {
  if (!document.hidden && props.active) ensureLoop()
}

watch(
  () => [props.active, props.nodes, props.mastery],
  () => {
    if (props.active) ensureLoop()
    else if (rafId) {
      window.cancelAnimationFrame(rafId)
      rafId = 0
    }
  }
)

onMounted(() => {
  syncCanvasSize()
  if (wrapRef.value && typeof ResizeObserver !== 'undefined') {
    // 回调里推迟到下一帧再改尺寸/重绘，避免同帧内「观察 → 改写 → 再次观察」形成 RO 循环
    ro = new ResizeObserver(() => {
      if (roRaf) return
      roRaf = window.requestAnimationFrame(() => {
        roRaf = 0
        syncCanvasSize()
        drawScene(performance.now())
      })
    })
    ro.observe(wrapRef.value)
  }
  document.addEventListener('visibilitychange', onVisibilityChange)
  ensureLoop()
})

onBeforeUnmount(() => {
  if (rafId) {
    window.cancelAnimationFrame(rafId)
    rafId = 0
  }
  if (roRaf) {
    window.cancelAnimationFrame(roRaf)
    roRaf = 0
  }
  ro?.disconnect()
  ro = null
  document.removeEventListener('visibilitychange', onVisibilityChange)
})
</script>

<template>
  <div
    ref="wrapRef"
    class="core3d"
    :class="{ 'is-hovering-node': Boolean(hovered && !hovered.isPlaceholder), 'is-borderless': borderless }"
    :data-spark="hovered?.node.kind === 'weak' || (hovered && hovered.node.value < 50) ? 'vermilion' : undefined"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerUp"
    @pointerleave="onPointerLeave"
  >
    <canvas ref="canvasRef" class="core3d__canvas" />

    <div class="core3d__hud-top num-tabular" aria-hidden="true">
      <span>三维掌握度</span>
      <span>θ {{ angleHud.theta }}° · φ {{ angleHud.phi }}°</span>
    </div>

    <div class="core3d__hud-bottom" aria-hidden="true">
      <span>拖动旋转 · 点击红点溯源先修链</span>
    </div>

    <div v-if="!nodes.length" class="core3d__empty">
      <span>星核待点亮</span>
      <small>上传首份试卷并完成归因后，这里会按薄弱点 / 章节生成节点</small>
    </div>

    <Transition name="tip-pop">
      <div
        v-if="hovered"
        class="core3d__tip"
        :class="hovered.node.kind === 'weak' || hovered.node.value < 50 ? 'is-weak' : 'is-ok'"
        :style="{ left: `${hovered.x}px`, top: `${hovered.y}px` }"
      >
        <div class="tip-row">
          <span class="tip-kind">{{ hovered.node.kind === 'weak' ? '薄弱根因' : '章节节点' }}</span>
          <strong class="tip-val num-tabular">{{ Math.round(hovered.node.value) }}%</strong>
        </div>
        <div class="tip-title">{{ hovered.node.label }}</div>
        <div v-if="!hovered.isPlaceholder" class="tip-hint">
          {{ hovered.node.kind === 'weak' ? '点击查看先修根因链 →' : '点击聚焦该章节 →' }}
        </div>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.core3d {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 204px;
  border-radius: 6px;
  border: 1px solid rgba(56, 189, 248, 0.2);
  background:
    radial-gradient(circle at 50% 50%, rgba(19, 34, 52, 0.92) 0%, rgba(14, 23, 34, 0.96) 100%);
  overflow: hidden;
  cursor: grab;
  user-select: none;
  /* 纵向手势还给页面滚动：触屏从星核上起手也能正常上下滑页面；
     横向手势仍交给脚本做旋转，避免整块区域变成「滑动黑洞」。 */
  touch-action: pan-y;
}

.core3d:active {
  cursor: grabbing;
}

.core3d.is-hovering-node {
  cursor: pointer;
}

.core3d__canvas {
  display: block;
  width: 100%;
  height: 100%;
}

.core3d__hud-top,
.core3d__hud-bottom {
  position: absolute;
  left: 9px;
  right: 9px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-family: var(--font-mono);
  font-size: 9.5px;
  letter-spacing: 0.06em;
  color: rgba(147, 172, 198, 0.78);
  pointer-events: none;
}

.core3d__hud-top {
  top: 7px;
}

.core3d__hud-bottom {
  bottom: 6px;
  justify-content: flex-start;
  color: rgba(115, 144, 172, 0.85);
}

.core3d.is-borderless {
  border: none;
  background: transparent;
  border-radius: 0;
}

.core3d.is-borderless .core3d__hud-top,
.core3d.is-borderless .core3d__hud-bottom {
  left: 16px;
  right: 18px;
  opacity: 0.72;
}

.core3d.is-borderless .core3d__hud-top {
  top: 14px;
}

.core3d.is-borderless .core3d__hud-bottom {
  bottom: 14px;
  justify-content: flex-end;
}

.core3d__empty {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 0 22px;
  text-align: center;
  pointer-events: none;
}

.core3d__empty span {
  font-family: var(--font-mono);
  font-size: 11px;
  letter-spacing: 0.12em;
  color: rgba(147, 197, 253, 0.82);
}

.core3d__empty small {
  font-size: 10.5px;
  line-height: 1.5;
  color: rgba(115, 144, 172, 0.78);
}

.core3d__tip {
  position: absolute;
  transform: translate(-50%, -100%);
  min-width: 126px;
  max-width: 190px;
  padding: 6px 9px;
  border-radius: 5px;
  background: rgba(15, 24, 36, 0.95);
  border: 1px solid rgba(56, 189, 248, 0.45);
  box-shadow: 0 8px 20px rgba(3, 8, 16, 0.65);
  pointer-events: none;
  z-index: 4;
}

.core3d__tip.is-weak {
  border-color: rgba(244, 63, 94, 0.62);
}

.tip-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 2px;
}

.tip-kind {
  font-family: var(--font-mono);
  font-size: 9.5px;
  color: #7dd3fc;
}

.core3d__tip.is-weak .tip-kind {
  color: #fda4af;
}

.tip-val {
  font-family: var(--font-mono);
  font-size: 11px;
  color: #edf5fe;
}

.tip-title {
  font-size: 11.5px;
  font-weight: 600;
  color: #edf5fe;
  line-height: 1.3;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tip-hint {
  margin-top: 2px;
  font-size: 10px;
  color: #93acc6;
}

.tip-pop-enter-active,
.tip-pop-leave-active {
  transition: opacity 0.14s ease, transform 0.14s ease;
}

.tip-pop-enter-from,
.tip-pop-leave-to {
  opacity: 0;
  transform: translate(-50%, -90%) scale(0.95);
}
</style>
