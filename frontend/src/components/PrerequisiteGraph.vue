<script setup lang="ts">
import { computed } from 'vue'
import type { PrerequisiteEdge, PrerequisiteNode } from '@/types/domain'

const props = defineProps<{
  nodes: PrerequisiteNode[]
  edges: PrerequisiteEdge[]
}>()

interface PositionedNode extends PrerequisiteNode {
  cx: number
  cy: number
}

const NODE_W = 168
const NODE_H = 66

const layout = computed(() => {
  if (!props.nodes.length) return { width: 580, height: 180, positioned: [] as PositionedNode[], edgePaths: [] as Array<{ d: string; hard: boolean }> }

  const maxDepth = Math.max(...props.nodes.map((n) => n.depth), 1)
  const columns = new Map<number, PrerequisiteNode[]>()
  for (const n of props.nodes) {
    // 深度越大越靠左（上游基础 -> 下游目标失分点）
    const col = maxDepth - n.depth
    const arr = columns.get(col) || []
    arr.push(n)
    columns.set(col, arr)
  }

  const colCount = maxDepth + 1
  const colGap = 212
  const rowGap = 92
  const padX = 24
  const padY = 26
  const maxRows = Math.max(...Array.from(columns.values()).map((a) => a.length), 1)
  const width = padX * 2 + (colCount - 1) * colGap + NODE_W
  const height = Math.max(150, padY * 2 + (maxRows - 1) * rowGap + NODE_H)

  const positioned: PositionedNode[] = []
  const byCode = new Map<string, PositionedNode>()

  for (let col = 0; col < colCount; col++) {
    const items = columns.get(col) || []
    const totalH = (items.length - 1) * rowGap + NODE_H
    const startY = (height - totalH) / 2
    items.forEach((node, idx) => {
      const pn: PositionedNode = {
        ...node,
        cx: padX + col * colGap + NODE_W / 2,
        cy: startY + idx * rowGap + NODE_H / 2
      }
      positioned.push(pn)
      byCode.set(node.code, pn)
    })
  }

  const edgePaths = props.edges
    .map((e) => {
      const src = byCode.get(e.from)
      const dst = byCode.get(e.to)
      if (!src || !dst) return null
      const x1 = src.cx + NODE_W / 2
      const y1 = src.cy
      const x2 = dst.cx - NODE_W / 2 - 4
      const y2 = dst.cy
      const mx = (x1 + x2) / 2
      return {
        d: `M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`,
        hard: e.edgeType === 'hard'
      }
    })
    .filter((x): x is { d: string; hard: boolean } => x !== null)

  return { width, height, positioned, edgePaths }
})

function masteryColor(score: number): string {
  if (score < 0.5) return '#C63B2B'
  if (score < 0.72) return '#B26A0E'
  return '#1B7A58'
}
</script>

<template>
  <div class="prereq-wrap">
    <div class="prereq-legend">
      <span class="legend-item"><i class="dot dot--root" />上游薄弱根因</span>
      <span class="legend-item"><i class="dot dot--target" />本题失分点</span>
      <span class="legend-item"><i class="line-solid" />强先修 (hard)</span>
      <span class="legend-item"><i class="line-dash" />关联先修 (soft)</span>
    </div>
    <div class="svg-scroll">
      <svg
        :viewBox="`0 0 ${layout.width} ${layout.height}`"
        :style="{ width: '100%', maxWidth: `${layout.width}px`, height: 'auto', display: 'block', margin: '0 auto' }"
      >
        <defs>
          <marker id="arrow-hard" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1.5 L 8.5 5 L 0 8.5 z" fill="#1D3B63" />
          </marker>
          <marker id="arrow-soft" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1.5 L 8.5 5 L 0 8.5 z" fill="#94A0B0" />
          </marker>
        </defs>

        <path
          v-for="(edge, idx) in layout.edgePaths"
          :key="idx"
          :d="edge.d"
          fill="none"
          :stroke="edge.hard ? '#1D3B63' : '#94A0B0'"
          :stroke-width="edge.hard ? 1.8 : 1.3"
          :stroke-dasharray="edge.hard ? undefined : '5 4'"
          :marker-end="edge.hard ? 'url(#arrow-hard)' : 'url(#arrow-soft)'"
        />

        <g
          v-for="node in layout.positioned"
          :key="node.code"
          :transform="`translate(${node.cx - NODE_W / 2}, ${node.cy - NODE_H / 2})`"
        >
          <rect
            :width="NODE_W"
            :height="NODE_H"
            rx="9"
            :fill="node.isRootCause ? '#FDF0EE' : node.isTarget ? '#EAF0F7' : '#FFFFFF'"
            :stroke="node.isRootCause ? '#C63B2B' : node.isTarget ? '#1D3B63' : '#D3CCC0'"
            :stroke-width="node.isRootCause || node.isTarget ? 1.8 : 1.1"
          />
          <text x="11" y="21" font-size="10.5" font-family="Consolas, monospace" fill="#6E7A8A">
            {{ node.code }} · {{ node.isRootCause ? '根因' : node.isTarget ? '失分点' : '先修' }}
          </text>
          <text x="11" y="40" font-size="12.5" font-weight="600" fill="#182230">
            {{ node.name.length > 11 ? node.name.slice(0, 11) + '…' : node.name }}
          </text>
          <!-- 掌握度迷你条 -->
          <rect x="11" y="51" width="106" height="5" rx="2.5" fill="#ECE8DF" />
          <rect
            x="11"
            y="51"
            :width="Math.max(8, Math.round(node.mastery * 106))"
            height="5"
            rx="2.5"
            :fill="masteryColor(node.mastery)"
          />
          <text x="157" y="57" text-anchor="end" font-size="10.5" font-weight="700" font-family="Consolas, monospace" :fill="masteryColor(node.mastery)">
            {{ Math.round(node.mastery * 100) }}%
          </text>
        </g>
      </svg>
    </div>
  </div>
</template>

<style scoped>
.prereq-wrap {
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  padding: 12px 14px;
}

.prereq-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  font-size: 11.5px;
  color: var(--ink-muted);
  margin-bottom: 8px;
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  display: inline-block;
}
.dot--root {
  background: var(--vermilion);
}
.dot--target {
  background: var(--brand-indigo);
}

.line-solid,
.line-dash {
  width: 16px;
  height: 0;
  display: inline-block;
  border-top: 2px solid var(--brand-indigo);
}
.line-dash {
  border-top-style: dashed;
  border-top-color: var(--ink-subtle);
}

.svg-scroll {
  overflow-x: auto;
}
</style>
