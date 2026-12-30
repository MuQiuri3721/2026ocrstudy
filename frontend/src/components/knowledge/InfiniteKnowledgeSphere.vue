<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ArrowUpRight, Compass, Pause, Play, Shuffle } from 'lucide-vue-next'
import type { ObsidianGraphEdge, ObsidianGraphNode } from '@/types/domain'
import { reduceMotion, useScrollResume } from '@/composables/useMotion'

const props = withDefaults(
  defineProps<{
    nodes: ObsidianGraphNode[]
    edges: ObsidianGraphEdge[]
    descriptions?: Record<string, string>
    count?: number
    tileSize?: number
    roundness?: number
    zoom?: number
    pullBack?: number
    stretch?: number
    inertia?: number
    autoplay?: number
    grayscale?: boolean
    dim?: number
    intro?: boolean
    showInfo?: boolean
    active?: boolean
  }>(),
  {
    descriptions: () => ({}),
    count: 56,
    tileSize: 0.63,
    roundness: 0.2,
    zoom: 1.65,
    pullBack: 1,
    stretch: 0.6,
    inertia: 0.6,
    autoplay: 3,
    grayscale: true,
    dim: 0.5,
    intro: true,
    showInfo: true,
    active: true
  }
)

const emit = defineEmits<{
  (e: 'open', node: ObsidianGraphNode): void
}>()

type Quat = [number, number, number, number] // x, y, z, w
type Vec3 = [number, number, number]

const CATEGORY_META: Record<string, { label: string; short: string; color: string }> = {
  moc: { label: '00-MOC 总图', short: 'MOC', color: '#38BDF8' },
  exam: { label: '01-试卷归档', short: '试卷', color: '#B25BF5' },
  mistake: { label: '02-错题原子卡', short: '错题', color: '#F43F5E' },
  kp: { label: '03-知识点星图', short: '考点', color: '#2DD4BF' },
  knowledge: { label: '03-知识点星图', short: '考点', color: '#2DD4BF' },
  profile: { label: '04-个人画像', short: '画像', color: '#F5B731' },
  note: { label: '05-手写笔记', short: '笔记', color: '#F472B6' },
  file: { label: '双链笔记', short: '笔记', color: '#7D95B2' }
}

function getCatMeta(type: string) {
  return CATEGORY_META[type] || CATEGORY_META.kp
}

function cleanTitle(raw: string): string {
  const clean = raw.replace(/^TSK-\d{8}-\d{4}-/, '')
  const sep = clean.lastIndexOf(' · ')
  return sep >= 0 ? clean.slice(sep + 3) : clean
}

/* ---------------- Quaternion & Vec3 Helpers ---------------- */
function quatIdentity(): Quat {
  return [0, 0, 0, 1]
}

function quatNorm(q: Quat): Quat {
  const len = Math.hypot(q[0], q[1], q[2], q[3]) || 1
  return [q[0] / len, q[1] / len, q[2] / len, q[3] / len]
}

function quatMul(a: Quat, b: Quat): Quat {
  const [ax, ay, az, aw] = a
  const [bx, by, bz, bw] = b
  return [
    aw * bx + ax * bw + ay * bz - az * by,
    aw * by - ax * bz + ay * bw + az * bx,
    aw * bz + ax * by - ay * bx + az * bw,
    aw * bw - ax * bx - ay * by - az * bz
  ]
}

function quatFromAxisAngle(axis: Vec3, angle: number): Quat {
  const half = angle * 0.5
  const s = Math.sin(half)
  const len = Math.hypot(axis[0], axis[1], axis[2]) || 1
  return [(axis[0] / len) * s, (axis[1] / len) * s, (axis[2] / len) * s, Math.cos(half)]
}

function quatRotateVec3(q: Quat, v: Vec3): Vec3 {
  const [qx, qy, qz, qw] = q
  const [vx, vy, vz] = v
  const ix = qw * vx + qy * vz - qz * vy
  const iy = qw * vy + qz * vx - qx * vz
  const iz = qw * vz + qx * vy - qy * vx
  const iw = -qx * vx - qy * vy - qz * vz
  return [
    ix * qw + iw * -qx + iy * -qz - iz * -qy,
    iy * qw + iw * -qy + iz * -qx - ix * -qz,
    iz * qw + iw * -qz + ix * -qy - iy * -qx
  ]
}

function quatSlerp(a: Quat, b: Quat, t: number): Quat {
  let [bx, by, bz, bw] = b
  let dot = a[0] * bx + a[1] * by + a[2] * bz + a[3] * bw
  if (dot < 0) {
    dot = -dot
    bx = -bx
    by = -by
    bz = -bz
    bw = -bw
  }
  if (dot > 0.9995) {
    return quatNorm([
      a[0] + (bx - a[0]) * t,
      a[1] + (by - a[1]) * t,
      a[2] + (bz - a[2]) * t,
      a[3] + (bw - a[3]) * t
    ])
  }
  const theta0 = Math.acos(Math.min(1, Math.max(-1, dot)))
  const theta = theta0 * t
  const sinTheta = Math.sin(theta)
  const sinTheta0 = Math.sin(theta0)
  const s0 = Math.cos(theta) - (dot * sinTheta) / sinTheta0
  const s1 = sinTheta / sinTheta0
  return [a[0] * s0 + bx * s1, a[1] * s0 + by * s1, a[2] * s0 + bz * s1, a[3] * s0 + bw * s1]
}

function quatFromUnitVectors(from: Vec3, to: Vec3): Quat {
  const fLen = Math.hypot(from[0], from[1], from[2]) || 1
  const tLen = Math.hypot(to[0], to[1], to[2]) || 1
  const fx = from[0] / fLen
  const fy = from[1] / fLen
  const fz = from[2] / fLen
  const tx = to[0] / tLen
  const ty = to[1] / tLen
  const tz = to[2] / tLen
  const dot = fx * tx + fy * ty + fz * tz
  if (dot < -0.9999) {
    let ax = 1
    let ay = 0
    let az = 0
    if (Math.abs(fx) > 0.9) {
      ax = 0
      ay = 1
    }
    const cx = fy * az - fz * ay
    const cy = fz * ax - fx * az
    const cz = fx * ay - fy * ax
    return quatFromAxisAngle([cx, cy, cz], Math.PI)
  }
  const cx = fy * tz - fz * ty
  const cy = fz * tx - fx * tz
  const cz = fx * ty - fy * tx
  return quatNorm([cx, cy, cz, 1 + dot])
}

/* ---------------- Graph Topology & Texture Cache ---------------- */
interface SphereTile {
  index: number
  pos: Vec3
  node: ObsidianGraphNode
}

interface CardTexturePair {
  color: HTMLCanvasElement
  mono: HTMLCanvasElement
}

const degreeMap = computed(() => {
  const map = new Map<string, number>()
  for (const e of props.edges) {
    map.set(e.source, (map.get(e.source) || 0) + 1)
    map.set(e.target, (map.get(e.target) || 0) + 1)
  }
  return map
})

const neighborMap = computed(() => {
  const byId = new Map(props.nodes.map((n) => [n.id, n]))
  const map = new Map<string, Array<{ node: ObsidianGraphNode; relation: ObsidianGraphEdge['relation'] }>>()
  for (const e of props.edges) {
    const src = byId.get(e.source)
    const dst = byId.get(e.target)
    if (!src || !dst) continue
    const listA = map.get(src.id) || []
    if (!listA.some((x) => x.node.id === dst.id)) listA.push({ node: dst, relation: e.relation })
    map.set(src.id, listA)

    const listB = map.get(dst.id) || []
    if (!listB.some((x) => x.node.id === src.id)) listB.push({ node: src, relation: e.relation })
    map.set(dst.id, listB)
  }
  return map
})

const availableCategories = computed(() => {
  const seen = new Set<string>()
  const out: Array<{ key: string; short: string; color: string }> = []
  for (const n of props.nodes) {
    const norm = n.type === 'knowledge' ? 'kp' : n.type
    if (seen.has(norm)) continue
    seen.add(norm)
    const m = getCatMeta(norm)
    out.push({ key: norm, short: m.short, color: m.color })
  }
  return out
})

const effectiveCount = computed(() => {
  if (!props.nodes.length) return 0
  return Math.max(24, Math.min(props.count, Math.max(32, props.nodes.length * 4)))
})

const sphereTiles = computed<SphereTile[]>(() => {
  const n = effectiveCount.value
  if (!n || !props.nodes.length) return []
  const golden = Math.PI * (3 - Math.sqrt(5))
  const out: SphereTile[] = []
  for (let i = 0; i < n; i += 1) {
    const y = n === 1 ? 0 : 1 - (i / (n - 1)) * 2
    const r = Math.sqrt(Math.max(0, 1 - y * y))
    const theta = golden * i
    out.push({
      index: i,
      pos: [Math.cos(theta) * r, y, Math.sin(theta) * r],
      node: props.nodes[i % props.nodes.length]
    })
  }
  return out
})

const textureCache = new Map<string, CardTexturePair>()

function drawRoundedRectPath(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  const rad = Math.min(r, w * 0.45, h * 0.45)
  ctx.beginPath()
  ctx.moveTo(x + rad, y)
  ctx.lineTo(x + w - rad, y)
  ctx.quadraticCurveTo(x + w, y, x + w, y + rad)
  ctx.lineTo(x + w, y + h - rad)
  ctx.quadraticCurveTo(x + w, y + h, x + w - rad, y + h)
  ctx.lineTo(x + rad, y + h)
  ctx.quadraticCurveTo(x, y + h, x, y + h - rad)
  ctx.lineTo(x, y + rad)
  ctx.quadraticCurveTo(x, y, x + rad, y)
  ctx.closePath()
}

function wrapLines(ctx: CanvasRenderingContext2D, text: string, maxW: number, maxLines: number): string[] {
  const lines: string[] = []
  let current = ''
  for (const ch of text) {
    const next = current + ch
    if (ctx.measureText(next).width > maxW && current) {
      lines.push(current)
      current = ch
      if (lines.length >= maxLines) break
    } else {
      current = next
    }
  }
  if (current && lines.length < maxLines) {
    lines.push(current)
  } else if (current && lines.length === maxLines) {
    const last = lines[maxLines - 1]
    lines[maxLines - 1] = last.slice(0, Math.max(1, last.length - 1)) + '…'
  }
  return lines
}

function renderCardCanvas(node: ObsidianGraphNode, mono: boolean): HTMLCanvasElement {
  const size = 240
  const canvas = document.createElement('canvas')
  canvas.width = size
  canvas.height = size
  const ctx = canvas.getContext('2d')!
  const meta = getCatMeta(node.type)
  const accent = mono ? '#6E88A4' : meta.color
  const rad = Math.round(props.roundness * 64)

  ctx.save()
  drawRoundedRectPath(ctx, 2, 2, size - 4, size - 4, rad)
  ctx.clip()

  // Deep blueprint card fill
  const bg = ctx.createLinearGradient(0, 0, size, size)
  if (mono) {
    bg.addColorStop(0, '#162231')
    bg.addColorStop(1, '#101A26')
  } else {
    bg.addColorStop(0, '#1D2F45')
    bg.addColorStop(1, '#121E2E')
  }
  ctx.fillStyle = bg
  ctx.fillRect(0, 0, size, size)

  // Subtle internal coordinate hairline grid
  ctx.strokeStyle = mono ? 'rgba(125, 149, 178, 0.06)' : 'rgba(56, 189, 248, 0.07)'
  ctx.lineWidth = 1
  for (let g = 40; g < size; g += 40) {
    ctx.beginPath()
    ctx.moveTo(g, 0)
    ctx.lineTo(g, size)
    ctx.moveTo(0, g)
    ctx.lineTo(size, g)
    ctx.stroke()
  }

  // Top accent bar
  ctx.fillStyle = accent
  ctx.fillRect(0, 0, size, 4)

  // Procedural geometric emblem in top-right
  ctx.save()
  ctx.translate(size - 44, 46)
  ctx.strokeStyle = accent
  ctx.globalAlpha = mono ? 0.25 : 0.48
  ctx.lineWidth = 1.5
  if (node.type === 'mistake') {
    // Vermilion seal stamp
    ctx.strokeRect(-14, -14, 28, 28)
    ctx.beginPath()
    ctx.moveTo(-8, -8)
    ctx.lineTo(8, 8)
    ctx.moveTo(8, -8)
    ctx.lineTo(-8, 8)
    ctx.stroke()
  } else if (node.type === 'moc') {
    // Concentric reticle
    ctx.beginPath()
    ctx.arc(0, 0, 15, 0, Math.PI * 2)
    ctx.moveTo(-20, 0)
    ctx.lineTo(20, 0)
    ctx.moveTo(0, -20)
    ctx.lineTo(0, 20)
    ctx.stroke()
  } else {
    // Triad network emblem
    ctx.beginPath()
    ctx.moveTo(0, -14)
    ctx.lineTo(13, 10)
    ctx.lineTo(-13, 10)
    ctx.closePath()
    ctx.stroke()
  }
  ctx.restore()

  // Category tag
  ctx.fillStyle = accent
  ctx.font = '600 13px "JetBrains Mono", Consolas, monospace'
  ctx.fillText(meta.short.toUpperCase(), 20, 34)

  // Title
  const title = cleanTitle(node.label)
  ctx.fillStyle = mono ? '#A8BDD4' : '#EDF5FE'
  ctx.font = '700 22px "Inter", "HarmonyOS Sans SC", "Microsoft YaHei UI", sans-serif'
  const lines = wrapLines(ctx, title, size - 40, 3)
  let y = 78
  for (const line of lines) {
    ctx.fillText(line, 20, y)
    y += 30
  }

  // Bottom degree & mastery bar
  const deg = degreeMap.value.get(node.id) || 0
  ctx.fillStyle = mono ? '#7390AC' : '#93ACC6'
  ctx.font = '500 13px "JetBrains Mono", Consolas, monospace'
  ctx.fillText(`${deg} LINKS`, 20, size - 26)

  if (node.mastery != null) {
    const pct = Math.round(node.mastery * 100)
    ctx.textAlign = 'right'
    ctx.fillStyle = accent
    ctx.fillText(`${pct}%`, size - 20, size - 26)
    ctx.textAlign = 'left'

    ctx.fillStyle = 'rgba(13, 21, 32, 0.9)'
    ctx.fillRect(20, size - 15, size - 40, 4)
    ctx.fillStyle = accent
    ctx.fillRect(20, size - 15, Math.max(6, ((size - 40) * pct) / 100), 4)
  }

  // L-shaped optical corners
  ctx.strokeStyle = accent
  ctx.globalAlpha = mono ? 0.35 : 0.72
  ctx.lineWidth = 2
  const m = 10
  const arm = 10
  ctx.beginPath()
  ctx.moveTo(m, m + arm)
  ctx.lineTo(m, m)
  ctx.lineTo(m + arm, m)
  ctx.moveTo(size - m - arm, m)
  ctx.lineTo(size - m, m)
  ctx.lineTo(size - m, m + arm)
  ctx.moveTo(m, size - m - arm)
  ctx.lineTo(m, size - m)
  ctx.lineTo(m + arm, size - m)
  ctx.moveTo(size - m - arm, size - m)
  ctx.lineTo(size - m, size - m)
  ctx.lineTo(size - m, size - m - arm)
  ctx.stroke()

  ctx.restore()

  // Crisp outer border
  drawRoundedRectPath(ctx, 2, 2, size - 4, size - 4, rad)
  ctx.strokeStyle = mono ? 'rgba(56, 189, 248, 0.14)' : accent
  ctx.globalAlpha = mono ? 1 : 0.45
  ctx.lineWidth = 1.5
  ctx.stroke()
  ctx.globalAlpha = 1

  return canvas
}

function rebuildTextures() {
  textureCache.clear()
  for (const n of props.nodes) {
    textureCache.set(n.id, {
      color: renderCardCanvas(n, false),
      mono: renderCardCanvas(n, true)
    })
  }
}

/* ---------------- Trackball Physics & Interaction State ---------------- */
const hostRef = ref<HTMLElement | null>(null)
const canvasRef = ref<HTMLCanvasElement | null>(null)

let width = 800
let height = 560
let dpr = 1

let orientation: Quat = quatNorm(quatMul(quatFromAxisAngle([0, 1, 0], -0.35), quatFromAxisAngle([1, 0, 0], 0.22)))
let snapTargetQuat: Quat | null = null
let snapSlerpProgress = 0

let dragging = false
let dragDownPos = { x: 0, y: 0 }
let lastPointerPos = { x: 0, y: 0 }
let pointerTravel = 0
let lastInteractionAt = performance.now()
let lastMoveAt = performance.now()

let velAxis: Vec3 = [0, 1, 0]
let velAngle = 0
let pullBackCurrent = 0
let stretchCurrent: [number, number] = [0, 0]
let currentZoom = props.zoom
let introProgress = props.intro ? 0 : 1
let introStartAt = performance.now()

const isMoving = ref(false)
const autoplayPaused = ref(false)
const hudHovered = ref(false)
const activeTileIdx = ref(0)

const activeTile = computed(() => sphereTiles.value[activeTileIdx.value] || null)
const activeNode = computed(() => activeTile.value?.node || props.nodes[0] || null)
const activeCat = computed(() => getCatMeta(activeNode.value?.type || 'kp'))
const activeDegree = computed(() => (activeNode.value ? degreeMap.value.get(activeNode.value.id) || 0 : 0))
const activeNeighbors = computed(() =>
  activeNode.value ? (neighborMap.value.get(activeNode.value.id) || []).slice(0, 4) : []
)
const activeDescription = computed(() => {
  const n = activeNode.value
  if (!n) return ''
  return props.descriptions[n.path] || n.path || '点击卡片打开完整 Markdown 笔记与双链上下文'
})

interface ProjectedTile {
  tile: SphereTile
  sx: number
  sy: number
  z: number
  px: number
  py: number
  cosTilt: number
  radialAngle: number
  drawSize: number
}

let lastProjectedTiles: ProjectedTile[] = []

function findClosestTileForNodeId(nodeId: string): SphereTile | null {
  let best: SphereTile | null = null
  let bestZ = -2
  for (const t of sphereTiles.value) {
    if (t.node.id !== nodeId) continue
    const rotated = quatRotateVec3(orientation, t.pos)
    if (rotated[2] > bestZ) {
      bestZ = rotated[2]
      best = t
    }
  }
  return best
}

function snapToTile(tile: SphereTile) {
  const rotated = quatRotateVec3(orientation, tile.pos)
  const delta = quatFromUnitVectors(rotated, [0, 0, 1])
  snapTargetQuat = quatNorm(quatMul(delta, orientation))
  snapSlerpProgress = 0
  velAngle = 0
  activeTileIdx.value = tile.index
  lastInteractionAt = performance.now()
  ensureLoop()
}

function focusNodeById(nodeId: string) {
  const tile = findClosestTileForNodeId(nodeId)
  if (tile) snapToTile(tile)
}

function focusCategory(catKey: string) {
  const matching = props.nodes.filter((n) => (n.type === 'knowledge' ? 'kp' : n.type) === catKey)
  if (!matching.length) return
  const curId = activeNode.value?.id
  const next = matching.find((n) => n.id !== curId) || matching[0]
  focusNodeById(next.id)
}

function jumpRandomNode() {
  if (!props.nodes.length) return
  const pool = props.nodes.length > 1 ? props.nodes.filter((n) => n.id !== activeNode.value?.id) : props.nodes
  const pick = pool[Math.floor(Math.random() * pool.length)]
  if (pick) focusNodeById(pick.id)
}

function triggerOpenActive() {
  if (activeNode.value) emit('open', activeNode.value)
}

/* ---------------- Rendering ---------------- */
let rafId = 0
let lastTs = 0
let ro: ResizeObserver | null = null

function syncSize() {
  const host = hostRef.value
  const canvas = canvasRef.value
  if (!host || !canvas) return
  const r = host.getBoundingClientRect()
  if (r.width <= 0 || r.height <= 0) return
  width = r.width
  height = r.height
  dpr = Math.min(2, window.devicePixelRatio || 1)
  canvas.width = Math.round(r.width * dpr)
  canvas.height = Math.round(r.height * dpr)
}

function projectSphere(now: number) {
  const tiles = sphereTiles.value
  if (!tiles.length) {
    lastProjectedTiles = []
    return
  }

  const minDim = Math.min(width, height)
  const camDist = 3.2 - (currentZoom - 1.65) * 0.72 + pullBackCurrent * 0.55 + (1 - introProgress) * 1.4
  const sphereScale = minDim * 0.43 * currentZoom * (0.72 + introProgress * 0.28)
  const cx = width * 0.5
  const cy = height * 0.48
  const baseTilePx = minDim * 0.24 * props.tileSize * currentZoom * (0.78 + introProgress * 0.22)

  const projected: ProjectedTile[] = []
  let frontMostIdx = 0
  let frontMostZ = -99

  for (const tile of tiles) {
    const [rx, ry, rz] = quatRotateVec3(orientation, tile.pos)
    if (rz > frontMostZ) {
      frontMostZ = rz
      frontMostIdx = tile.index
    }
    if (rz < -0.22) continue

    const factor = camDist / (camDist + (1 - rz) * 1.15)
    const sx = cx + rx * sphereScale * factor
    const sy = cy - ry * sphereScale * factor
    const cosTilt = Math.max(0.22, Math.min(1, rz * 0.85 + 0.18))
    const radialAngle = Math.atan2(-ry, rx)
    const drawSize = baseTilePx * (0.58 + Math.max(0, rz) * 0.56) * factor

    projected.push({
      tile,
      sx,
      sy,
      z: rz,
      px: rx,
      py: ry,
      cosTilt,
      radialAngle,
      drawSize
    })
  }

  projected.sort((a, b) => a.z - b.z)
  lastProjectedTiles = projected
  if (!dragging && frontMostIdx !== activeTileIdx.value) {
    activeTileIdx.value = frontMostIdx
  }

  drawCanvas(now, cx, cy, sphereScale, camDist, projected)
}

function drawCanvas(
  now: number,
  cx: number,
  cy: number,
  sphereScale: number,
  camDist: number,
  projected: ProjectedTile[]
) {
  const canvas = canvasRef.value
  const ctx = canvas?.getContext('2d')
  if (!canvas || !ctx) return

  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, width, height)

  // 1. Subtle Blueprint Globe Wireframe Rings
  ctx.save()
  for (let ringIdx = 0; ringIdx < 3; ringIdx += 1) {
    const axisTilt = ringIdx === 0 ? 0 : ringIdx === 1 ? Math.PI * 0.35 : -Math.PI * 0.35
    ctx.beginPath()
    const steps = 64
    let started = false
    for (let s = 0; s <= steps; s += 1) {
      const a = (s / steps) * Math.PI * 2
      const v: Vec3 =
        ringIdx === 0
          ? [Math.cos(a), 0, Math.sin(a)]
          : [Math.cos(a) * Math.cos(axisTilt), Math.sin(a), Math.cos(a) * Math.sin(axisTilt)]
      const [rx, ry, rz] = quatRotateVec3(orientation, v)
      if (rz < -0.15) {
        started = false
        continue
      }
      const factor = camDist / (camDist + (1 - rz) * 1.15)
      const px = cx + rx * sphereScale * factor
      const py = cy - ry * sphereScale * factor
      if (!started) {
        ctx.moveTo(px, py)
        started = true
      } else {
        ctx.lineTo(px, py)
      }
    }
    ctx.strokeStyle = 'rgba(56, 189, 248, 0.11)'
    ctx.lineWidth = 1
    ctx.setLineDash([4, 6])
    ctx.stroke()
  }
  ctx.setLineDash([])
  ctx.restore()

  // 2. Render Sorted Tiles with Spherical Foreshortening
  const frontId = activeTileIdx.value
  let frontPt: ProjectedTile | null = null

  for (const pt of projected) {
    const pair = textureCache.get(pt.tile.node.id)
    if (!pair) continue

    const isFront = pt.tile.index === frontId && !isMoving.value
    if (pt.tile.index === frontId) frontPt = pt

    const focusWeight = Math.max(0, Math.min(1, (pt.z - 0.55) / 0.45))
    const useColor = !props.grayscale || focusWeight > 0.72 || isFront
    const img = useColor ? pair.color : pair.mono

    const depthAlpha = Math.max(0.16, Math.min(1, 0.24 + (pt.z + 0.2) * 0.76))
    const dimFactor = isFront ? 1 : 1 - props.dim * (1 - focusWeight) * 0.68

    ctx.save()
    ctx.globalAlpha = depthAlpha * dimFactor
    ctx.translate(pt.sx, pt.sy)

    // Velocity stretch along drag direction
    const stretchMag = Math.hypot(stretchCurrent[0], stretchCurrent[1])
    if (stretchMag > 0.01) {
      const stretchAngle = Math.atan2(stretchCurrent[1], stretchCurrent[0])
      ctx.rotate(stretchAngle)
      ctx.scale(1 + Math.min(0.18, stretchMag * 0.14), 1 - Math.min(0.1, stretchMag * 0.07))
      ctx.rotate(-stretchAngle)
    }

    // Exact spherical tangent foreshortening
    ctx.rotate(pt.radialAngle)
    ctx.scale(pt.cosTilt, 1)
    ctx.rotate(-pt.radialAngle)

    const s = pt.drawSize * (isFront ? 1.07 : 1)
    ctx.drawImage(img, -s * 0.5, -s * 0.5, s, s)

    // Vivid focus reticle for settled front card
    if (isFront) {
      const cat = getCatMeta(pt.tile.node.type)
      ctx.strokeStyle = cat.color
      ctx.lineWidth = 2
      ctx.shadowColor = cat.color
      ctx.shadowBlur = 18
      const r = Math.round(props.roundness * 0.26 * s)
      drawRoundedRectPath(ctx, -s * 0.5, -s * 0.5, s, s, r)
      ctx.stroke()
    }

    ctx.restore()
  }

  // 3. Draw 3D Knowledge Graph Relation Arcs from Active Center Tile to Visible Neighbors
  if (frontPt && !isMoving.value) {
    const neighbors = neighborMap.value.get(frontPt.tile.node.id) || []
    const drawnTargets = new Set<string>()
    const pulseT = (now * 0.00075) % 1

    for (const nb of neighbors.slice(0, 6)) {
      if (drawnTargets.has(nb.node.id)) continue
      // Find closest projected tile for this neighbor
      let bestTarget: ProjectedTile | null = null
      let bestZ = -1
      for (const cand of projected) {
        if (cand.tile.node.id === nb.node.id && cand.tile.index !== frontPt.tile.index && cand.z > bestZ) {
          bestZ = cand.z
          bestTarget = cand
        }
      }
      if (!bestTarget) continue
      drawnTargets.add(nb.node.id)

      const isPrereq = nb.relation === 'prerequisite'
      const mx = (frontPt.sx + bestTarget.sx) * 0.5
      const my = (frontPt.sy + bestTarget.sy) * 0.5
      const dx = bestTarget.sx - frontPt.sx
      const dy = bestTarget.sy - frontPt.sy
      const dist = Math.hypot(dx, dy) || 1
      const arch = Math.min(85, dist * 0.26)
      const cxCtrl = mx + (-dy / dist) * arch * 0.35
      const cyCtrl = my - arch

      ctx.save()
      ctx.beginPath()
      ctx.moveTo(frontPt.sx, frontPt.sy)
      ctx.quadraticCurveTo(cxCtrl, cyCtrl, bestTarget.sx, bestTarget.sy)
      ctx.strokeStyle = isPrereq ? 'rgba(56, 189, 248, 0.72)' : 'rgba(147, 172, 198, 0.38)'
      ctx.lineWidth = isPrereq ? 1.8 : 1.15
      if (!isPrereq) ctx.setLineDash([4, 5])
      ctx.stroke()
      ctx.setLineDash([])

      // Traveling optical pulse along prerequisite edge
      if (isPrereq) {
        const omt = 1 - pulseT
        const px = omt * omt * frontPt.sx + 2 * omt * pulseT * cxCtrl + pulseT * pulseT * bestTarget.sx
        const py = omt * omt * frontPt.sy + 2 * omt * pulseT * cyCtrl + pulseT * pulseT * bestTarget.sy
        ctx.beginPath()
        ctx.arc(px, py, 3.2, 0, Math.PI * 2)
        ctx.fillStyle = '#7DD3FC'
        ctx.shadowColor = '#38BDF8'
        ctx.shadowBlur = 10
        ctx.fill()
      }
      ctx.restore()
    }
  }
}

/* ---------------- Animation Loop ---------------- */
function shouldRunLoop() {
  if (!props.active) return false
  if (typeof document !== 'undefined') {
    if (document.hidden) return false
    if (document.documentElement.classList.contains('is-scrolling')) return false
  }
  return true
}

function tick(now: number) {
  const dt = lastTs ? Math.min(0.05, (now - lastTs) / 1000) : 0.016
  lastTs = now

  // Intro easing
  if (introProgress < 1) {
    const p = Math.min(1, (now - introStartAt) / 720)
    introProgress = 1 - Math.pow(1 - p, 3)
  }

  // PullBack & stretch spring recovery
  const targetPull = dragging ? props.pullBack : 0
  pullBackCurrent += (targetPull - pullBackCurrent) * Math.min(1, dt * 8)
  stretchCurrent[0] *= 0.85
  stretchCurrent[1] *= 0.85

  if (!dragging) {
    if (snapTargetQuat) {
      snapSlerpProgress = Math.min(1, snapSlerpProgress + dt * 4.4)
      const ease = 1 - Math.pow(1 - snapSlerpProgress, 3)
      orientation = quatSlerp(orientation, snapTargetQuat, ease)
      if (snapSlerpProgress >= 0.995) {
        orientation = snapTargetQuat
        snapTargetQuat = null
      }
    } else if (velAngle > 0.0012) {
      const dq = quatFromAxisAngle(velAxis, velAngle * dt * 60)
      orientation = quatNorm(quatMul(dq, orientation))
      const damping = 0.88 + Math.min(0.09, props.inertia * 0.09)
      velAngle *= damping
      lastMoveAt = now
      if (velAngle <= 0.004 && sphereTiles.value.length) {
        // Snap front-most tile cleanly to center
        const front = sphereTiles.value[activeTileIdx.value]
        if (front) snapToTile(front)
      }
    } else if (
      !reduceMotion() &&
      !autoplayPaused.value &&
      !hudHovered.value &&
      props.autoplay > 0 &&
      now - lastInteractionAt > props.autoplay * 1000
    ) {
      const drift = quatFromAxisAngle([0.28, 1, 0.12], dt * 0.16)
      orientation = quatNorm(quatMul(drift, orientation))
    }
  }

  isMoving.value = dragging || velAngle > 0.005 || now - lastMoveAt < 180

  projectSphere(now)

  if (shouldRunLoop()) {
    rafId = window.requestAnimationFrame(tick)
  } else {
    rafId = 0
  }
}

function ensureLoop() {
  if (!shouldRunLoop()) {
    projectSphere(performance.now())
    return
  }
  if (!rafId) {
    lastTs = 0
    rafId = window.requestAnimationFrame(tick)
  }
}

// 滚动期间停摆、停滚后唤醒，避免知识球停在最后一帧
useScrollResume(ensureLoop)

/* ---------------- Pointer & Wheel Handlers ---------------- */
function onPointerDown(e: PointerEvent) {
  if (e.button !== 0 && e.pointerType === 'mouse') return
  dragging = true
  snapTargetQuat = null
  pointerTravel = 0
  dragDownPos = { x: e.clientX, y: e.clientY }
  lastPointerPos = { x: e.clientX, y: e.clientY }
  lastInteractionAt = performance.now()
  lastMoveAt = performance.now()
  velAngle = 0
  ;(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId)
  ensureLoop()
}

function onPointerMove(e: PointerEvent) {
  if (!dragging) return
  const dx = e.clientX - lastPointerPos.x
  const dy = e.clientY - lastPointerPos.y
  lastPointerPos = { x: e.clientX, y: e.clientY }
  pointerTravel = Math.hypot(e.clientX - dragDownPos.x, e.clientY - dragDownPos.y)
  lastInteractionAt = performance.now()
  lastMoveAt = performance.now()

  const dist = Math.hypot(dx, dy)
  if (dist < 0.2) return

  const radius = Math.max(180, Math.min(width, height) * 0.48)
  const angle = (dist / radius) * 1.45
  const axis: Vec3 = [dy / dist, dx / dist, 0]
  const dq = quatFromAxisAngle(axis, angle)
  orientation = quatNorm(quatMul(dq, orientation))

  velAxis = axis
  velAngle = Math.min(0.085, angle)

  const stretchGain = props.stretch * 0.028
  stretchCurrent = [
    Math.max(-1, Math.min(1, dx * stretchGain)),
    Math.max(-1, Math.min(1, dy * stretchGain))
  ]
}

function onPointerUp(e: PointerEvent) {
  if (!dragging) return
  dragging = false
  lastInteractionAt = performance.now()

  if (pointerTravel < 6) {
    // Hit test clicked tile in canvas coordinates
    const rect = canvasRef.value?.getBoundingClientRect()
    if (rect) {
      const lx = e.clientX - rect.left
      const ly = e.clientY - rect.top
      for (let i = lastProjectedTiles.length - 1; i >= 0; i -= 1) {
        const pt = lastProjectedTiles[i]
        const half = pt.drawSize * 0.48
        if (Math.abs(lx - pt.sx) <= half && Math.abs(ly - pt.sy) <= half) {
          if (pt.tile.index === activeTileIdx.value) {
            emit('open', pt.tile.node)
          } else {
            snapToTile(pt.tile)
          }
          return
        }
      }
    }
  }
}

function onWheel(e: WheelEvent) {
  if (!e.ctrlKey && !e.metaKey) return
  e.preventDefault()
  currentZoom = Math.max(1.2, Math.min(2.15, currentZoom - e.deltaY * 0.0012))
  lastInteractionAt = performance.now()
  ensureLoop()
}

function onVisibilityChange() {
  if (!document.hidden && props.active) ensureLoop()
}

watch(
  () => [props.nodes, props.edges],
  () => {
    rebuildTextures()
    introProgress = props.intro ? 0 : 1
    introStartAt = performance.now()
    projectSphere(performance.now())
    ensureLoop()
  },
  { deep: true }
)

watch(
  () => props.active,
  (isActive) => {
    if (isActive) ensureLoop()
    else if (rafId) {
      window.cancelAnimationFrame(rafId)
      rafId = 0
    }
  }
)

onMounted(() => {
  syncSize()
  rebuildTextures()
  if (hostRef.value && typeof ResizeObserver !== 'undefined') {
    ro = new ResizeObserver(() => {
      syncSize()
      projectSphere(performance.now())
    })
    ro.observe(hostRef.value)
  }
  document.addEventListener('visibilitychange', onVisibilityChange)
  ensureLoop()
})

onBeforeUnmount(() => {
  if (rafId) {
    window.cancelAnimationFrame(rafId)
    rafId = 0
  }
  ro?.disconnect()
  ro = null
  textureCache.clear()
  document.removeEventListener('visibilitychange', onVisibilityChange)
})
</script>

<template>
  <div ref="hostRef" class="inf-sphere" @wheel="onWheel">
    <canvas
      ref="canvasRef"
      class="inf-sphere__canvas"
      @pointerdown="onPointerDown"
      @pointermove="onPointerMove"
      @pointerup="onPointerUp"
      @pointercancel="onPointerUp"
    />

    <!-- Top Blueprint Overlay Controls -->
    <div class="inf-top" @pointerenter="hudHovered = true" @pointerleave="hudHovered = false">
      <div class="inf-top__left">
        <span class="telemetry-tag">知识球面 · {{ nodes.length }} 节点 · {{ edges.length }} 条关联</span>
        <span class="inf-tip">按住拖拽 360° 漫游 · 单击卡片聚焦 / 再点打开</span>
      </div>

      <div class="inf-top__right">
        <div v-if="availableCategories.length" class="cat-jumps">
          <button
            v-for="cat in availableCategories"
            :key="cat.key"
            type="button"
            class="cat-jump-btn"
            :data-spark="cat.key === 'mistake' ? 'vermilion' : undefined"
            @click="focusCategory(cat.key)"
          >
            <i class="cj-dot" :style="{ background: cat.color }" />
            {{ cat.short }}
          </button>
        </div>
        <button
          type="button"
          class="ctrl-btn"
          :title="autoplayPaused ? '恢复自动巡航' : '暂停自动巡航'"
          @click="autoplayPaused = !autoplayPaused"
        >
          <Play v-if="autoplayPaused" :size="12" />
          <Pause v-else :size="12" />
        </button>
        <button type="button" class="ctrl-btn" title="随机定位节点" @click="jumpRandomNode">
          <Shuffle :size="12" />
        </button>
      </div>
    </div>

    <!-- Bottom Floating HUD (Active Node Details + Connected Neighbors + Action Button) -->
    <Transition name="hud-fade">
      <div
        v-if="showInfo && activeNode && !isMoving"
        class="inf-hud"
        @pointerenter="hudHovered = true"
        @pointerleave="hudHovered = false"
      >
        <div class="inf-info">
          <div class="inf-badges num-tabular">
            <span v-if="activeNode.type === 'mistake'" class="red-stamp">{{ activeCat.label }}</span>
            <span v-else class="inf-cat-pill">
              <i class="cj-dot" :style="{ background: activeCat.color }" />
              {{ activeCat.label }}
            </span>
            <span class="inf-meta-pill">{{ activeDegree }} 条双链</span>
            <span v-if="activeNode.mastery != null" class="inf-meta-pill">
              掌握 {{ Math.round(activeNode.mastery * 100) }}%
            </span>
          </div>

          <h3 class="inf-title">{{ cleanTitle(activeNode.label) }}</h3>
          <p class="inf-desc">{{ activeDescription }}</p>

          <div v-if="activeNeighbors.length" class="inf-neighbors">
            <span class="nb-label">关联跳转</span>
            <button
              v-for="nb in activeNeighbors"
              :key="nb.node.id"
              type="button"
              class="nb-chip"
              :class="{ 'is-prereq': nb.relation === 'prerequisite' }"
              :data-spark="nb.node.type === 'mistake' ? 'vermilion' : undefined"
              @click="focusNodeById(nb.node.id)"
            >
              <Compass :size="10" />
              <span>{{ cleanTitle(nb.node.label) }}</span>
            </button>
          </div>
        </div>

        <button
          type="button"
          class="inf-action"
          :class="{ 'is-vermilion': activeNode.type === 'mistake' }"
          :style="{ '--act-color': activeCat.color }"
          :data-spark="activeNode.type === 'mistake' ? 'vermilion' : undefined"
          title="打开该双链笔记"
          @click="triggerOpenActive"
        >
          <ArrowUpRight :size="20" />
          <span>打开</span>
        </button>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.inf-sphere {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 540px;
  border-radius: 8px;
  border: 1px solid var(--border-hairline);
  background:
    radial-gradient(circle at 50% 48%, rgba(30, 52, 78, 0.55) 0%, rgba(16, 26, 38, 0.92) 62%, #0e1722 100%);
  overflow: hidden;
  user-select: none;
}

.inf-sphere__canvas {
  display: block;
  width: 100%;
  height: 100%;
  cursor: grab;
  /* 纵向手势交给页面滚动，横向手势留给球体旋转 */
  touch-action: pan-y;
}

.inf-sphere__canvas:active {
  cursor: grabbing;
}

.inf-top {
  position: absolute;
  top: 12px;
  left: 14px;
  right: 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  pointer-events: none;
  z-index: 4;
}

.inf-top__left {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.inf-tip {
  font-size: 11px;
  color: var(--ink-muted);
}

.inf-top__right {
  display: flex;
  align-items: center;
  gap: 6px;
  pointer-events: auto;
  flex-wrap: wrap;
}

.cat-jumps {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px;
  border-radius: 6px;
  background: rgba(15, 24, 36, 0.86);
  border: 1px solid var(--border-hairline);
  backdrop-filter: blur(8px);
}

.cat-jump-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 8px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--ink-secondary);
  font-size: 11px;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.cat-jump-btn:hover {
  background: rgba(56, 189, 248, 0.16);
  color: #ffffff;
}

.cj-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
}

.ctrl-btn {
  width: 28px;
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: rgba(15, 24, 36, 0.86);
  color: var(--ink-secondary);
  cursor: pointer;
  backdrop-filter: blur(8px);
  transition: border-color 0.14s ease, color 0.14s ease;
}

.ctrl-btn:hover {
  border-color: rgba(56, 189, 248, 0.55);
  color: #ffffff;
}

/* Bottom HUD */
.inf-hud {
  position: absolute;
  left: 16px;
  right: 16px;
  bottom: 16px;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  pointer-events: none;
  z-index: 4;
}

.inf-info {
  max-width: 540px;
  padding: 12px 14px;
  border-radius: 8px;
  background: rgba(15, 24, 36, 0.88);
  border: 1px solid rgba(56, 189, 248, 0.24);
  backdrop-filter: blur(10px);
  box-shadow: 0 12px 30px rgba(4, 10, 18, 0.55);
  pointer-events: auto;
}

.inf-badges {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}

.inf-cat-pill,
.inf-meta-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 7px;
  border-radius: 4px;
  font-family: var(--font-mono);
  font-size: 10px;
  border: 1px solid var(--border-hairline);
  background: rgba(20, 31, 45, 0.9);
  color: var(--ink-secondary);
}

.inf-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  line-height: 1.25;
  color: #edf5fe;
}

.inf-desc {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--ink-muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.inf-neighbors {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 9px;
  padding-top: 8px;
  border-top: 1px solid rgba(41, 61, 84, 0.7);
}

.nb-label {
  font-family: var(--font-mono);
  font-size: 9.5px;
  color: var(--ink-subtle);
  margin-right: 2px;
}

.nb-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 4px;
  border: 1px solid var(--border-hairline);
  background: rgba(24, 36, 52, 0.9);
  color: var(--ink-secondary);
  font-size: 11px;
  font-family: var(--font-sans);
  cursor: pointer;
  max-width: 155px;
  transition: border-color 0.14s ease, color 0.14s ease, transform 0.14s ease;
}

.nb-chip span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nb-chip.is-prereq {
  border-color: rgba(56, 189, 248, 0.42);
  color: #7dd3fc;
}

.nb-chip:hover {
  border-color: #38bdf8;
  color: #ffffff;
  transform: translateY(-1px);
}

/* Iconic Circular Action Button */
.inf-action {
  pointer-events: auto;
  flex-shrink: 0;
  width: 62px;
  height: 62px;
  border-radius: 50%;
  border: 2px solid var(--act-color, #38bdf8);
  background: rgba(15, 24, 36, 0.92);
  color: #edf5fe;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  cursor: pointer;
  box-shadow: 0 8px 24px rgba(4, 10, 18, 0.55), 0 0 18px color-mix(in srgb, var(--act-color, #38bdf8) 35%, transparent);
  transition: transform 0.18s cubic-bezier(0.22, 1, 0.36, 1), background-color 0.18s ease, box-shadow 0.18s ease;
}

.inf-action span {
  font-size: 10px;
  font-weight: 600;
}

.inf-action:hover {
  transform: scale(1.07);
  background: color-mix(in srgb, var(--act-color, #38bdf8) 22%, #0f1824);
  box-shadow: 0 10px 28px rgba(4, 10, 18, 0.65), 0 0 26px color-mix(in srgb, var(--act-color, #38bdf8) 55%, transparent);
}

.hud-fade-enter-active,
.hud-fade-leave-active {
  transition: opacity 0.2s ease, transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}

.hud-fade-enter-from,
.hud-fade-leave-to {
  opacity: 0;
  transform: translateY(8px);
}

@media (max-width: 720px) {
  .inf-sphere {
    min-height: 268px;
    height: clamp(268px, 43dvh, 360px);
    border-radius: 14px;
  }
  .inf-top {
    top: 10px;
    left: 10px;
    right: 10px;
    gap: 6px;
  }
  .inf-top__left {
    display: none;
  }
  .inf-top__right {
    width: 100%;
    justify-content: space-between;
    flex-wrap: nowrap;
  }
  .cat-jumps {
    overflow-x: auto;
    max-width: calc(100% - 68px);
    scrollbar-width: none;
  }
  .cat-jump-btn {
    min-height: 28px !important;
    padding: 4px 7px;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .ctrl-btn {
    width: 30px;
    height: 30px;
    min-width: 30px !important;
    min-height: 30px !important;
    flex-shrink: 0;
  }
  .inf-hud {
    left: 10px;
    right: 10px;
    bottom: 10px;
    flex-direction: row;
    align-items: center;
    gap: 8px;
  }
  .inf-info {
    flex: 1;
    min-width: 0;
    padding: 9px 11px;
  }
  .inf-title {
    font-size: 14px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .inf-desc {
    font-size: 11px;
    -webkit-line-clamp: 1;
  }
  .inf-neighbors {
    display: none;
  }
  .inf-action {
    width: 48px;
    height: 48px;
    min-width: 48px !important;
    min-height: 48px !important;
  }
  .inf-action span {
    font-size: 9.5px;
  }
}
</style>
