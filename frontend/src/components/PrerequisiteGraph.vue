<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, watch } from 'vue'
import { VueFlow, MarkerType, Position, useVueFlow, type Edge, type Node } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { Controls } from '@vue-flow/controls'
import { useViewport } from '@/composables/useViewport'
import type { PrerequisiteEdge, PrerequisiteNode } from '@/types/domain'

const { isMobile } = useViewport()

const props = defineProps<{
  nodes: PrerequisiteNode[]
  edges: PrerequisiteEdge[]
}>()

const emit = defineEmits<{
  (e: 'navigate-kp', code: string): void
}>()

const { fitView, onNodesInitialized } = useVueFlow()

onNodesInitialized(() => {
  fitView({ padding: 0.2, minZoom: 0.22, duration: 200 })
})

const flowNodes = computed<Node[]>(() => {
  if (!props.nodes.length) return []
  const maxDepth = Math.max(...props.nodes.map((n) => n.depth), 1)
  const columns = new Map<number, PrerequisiteNode[]>()
  for (const n of props.nodes) {
    const col = maxDepth - n.depth
    const arr = columns.get(col) || []
    arr.push(n)
    columns.set(col, arr)
  }

  const colGap = 232
  const rowGap = 156
  const result: Node[] = []

  const colCount = maxDepth + 1
  for (let col = 0; col < colCount; col++) {
    const items = columns.get(col) || []
    const totalH = (items.length - 1) * rowGap
    const startY = -totalH / 2
    items.forEach((node, idx) => {
      result.push({
        id: node.code,
        type: 'kp',
        position: { x: col * colGap, y: startY + idx * rowGap },
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        data: node
      })
    })
  }
  return result
})

const flowEdges = computed<Edge[]>(() =>
  props.edges.map((e, idx) => {
    const isHard = e.edgeType === 'hard'
    return {
      id: `e-${e.from}-${e.to}-${idx}`,
      source: e.from,
      target: e.to,
      type: 'smoothstep',
      animated: isHard,
      style: {
        stroke: isHard ? '#38BDF8' : '#647D96',
        strokeWidth: isHard ? 2 : 1.5,
        strokeDasharray: isHard ? undefined : '5 4'
      },
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: isHard ? '#38BDF8' : '#647D96',
        width: 18,
        height: 18
      }
    }
  })
)

let fitTimer: number | null = null

watch(
  () => [props.nodes, props.edges],
  async () => {
    await nextTick()
    if (fitTimer !== null) window.clearTimeout(fitTimer)
    fitTimer = window.setTimeout(() => {
      fitTimer = null
      fitView({ padding: 0.2, minZoom: 0.22, duration: 280 })
    }, 60)
  },
  { deep: true, immediate: true }
)

onBeforeUnmount(() => {
  if (fitTimer !== null) {
    window.clearTimeout(fitTimer)
    fitTimer = null
  }
})

function masteryColor(score: number): string {
  if (score < 0.5) return '#FB7185'
  if (score < 0.72) return '#F5B731'
  return '#2DD4BF'
}
</script>

<template>
  <div class="prereq-shell">
    <div class="prereq-bar">
      <div class="prereq-legend">
        <span class="legend-item"><i class="dot dot--root" />上游薄弱根因</span>
        <span class="legend-item"><i class="dot dot--target" />本题失分点</span>
        <span class="legend-item"><i class="line-solid" />强先修</span>
        <span class="legend-item"><i class="line-dash" />关联先修</span>
      </div>
      <span class="drag-tip">{{ isMobile ? '双指缩放 · 单指拖拽节点' : '支持拖拽节点与滚轮缩放' }}</span>
    </div>

    <div class="flow-canvas">
      <VueFlow
        :nodes="flowNodes"
        :edges="flowEdges"
        :min-zoom="0.22"
        :max-zoom="1.8"
        fit-view-on-init
        class="zhiyue-flow"
      >
        <Background pattern-color="#293D54" :gap="18" :size="1" />
        <Controls position="bottom-right" :show-interactive="false" />

        <template #node-kp="{ data }">
          <div
            class="kp-node"
            :class="{
              'kp-node--root': data.isRootCause,
              'kp-node--target': data.isTarget
            }"
          >
            <div class="kp-node__top">
              <span
                class="kp-node__role"
                :class="{
                  'role--root': data.isRootCause,
                  'role--target': data.isTarget
                }"
              >
                {{ data.isRootCause ? '上游根因' : data.isTarget ? '失分点' : '先修前置' }}
              </span>
            </div>
            <div class="kp-node__name" :title="data.name">{{ data.name }}</div>
            <div class="kp-node__meter">
              <div class="meter-track">
                <div
                  class="meter-fill"
                  :style="{
                    width: `${data.untested ? 50 : Math.max(8, Math.round(data.mastery * 100))}%`,
                    backgroundColor: data.untested ? '#647D96' : masteryColor(data.mastery)
                  }"
                />
              </div>
              <span
                class="meter-val num-tabular"
                :style="{ color: data.untested ? '#93ACC6' : masteryColor(data.mastery) }"
              >
                {{ data.untested ? '待测' : `${Math.round(data.mastery * 100)}%` }}
              </span>
            </div>
            <button
              type="button"
              class="kp-node__jump nodrag"
              @click.stop="emit('navigate-kp', data.code)"
            >
              查看知识卡 →
            </button>
          </div>
        </template>
      </VueFlow>
    </div>
  </div>
</template>

<style scoped>
.prereq-shell {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  overflow: hidden;
}

.prereq-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  padding: 9px 13px;
  background: var(--bg-surface-muted);
  border-bottom: 1px solid var(--border-hairline);
}

.prereq-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 11.5px;
  color: var(--ink-secondary);
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.drag-tip {
  font-size: 11px;
  color: var(--ink-subtle);
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}
.dot--root {
  background: var(--vermilion);
}
.dot--target {
  background: var(--accent-indigo);
}

.line-solid,
.line-dash {
  width: 15px;
  height: 0;
  display: inline-block;
  border-top: 2px solid var(--accent-indigo);
}
.line-dash {
  border-top-style: dashed;
  border-top-color: var(--ink-subtle);
}

.flow-canvas {
  height: 320px;
  width: 100%;
  background: #131d2a;
}

.kp-node {
  width: 186px;
  padding: 10px 12px;
  border-radius: 8px;
  background: #1c2939;
  border: 1px solid #314863;
  box-shadow: 0 4px 14px rgba(4, 10, 20, 0.35);
  transition: box-shadow 0.16s ease, transform 0.16s ease;
}

.kp-node:hover {
  box-shadow: 0 8px 22px rgba(4, 10, 20, 0.5);
}

.kp-node--root {
  background: rgba(244, 63, 94, 0.14);
  border: 1.5px solid #f43f5e;
  box-shadow: 0 0 14px rgba(244, 63, 94, 0.22);
}

.kp-node--target {
  background: rgba(47, 148, 234, 0.16);
  border: 1.5px solid #38bdf8;
  box-shadow: 0 0 14px rgba(56, 189, 248, 0.22);
}

.kp-node__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 4px;
}

.kp-node__code {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-muted);
}

.kp-node__role {
  font-size: 10px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
}

.kp-node__role.role--root {
  background: rgba(244, 63, 94, 0.22);
  color: #fda4af;
}

.kp-node__role.role--target {
  background: rgba(56, 189, 248, 0.2);
  color: #7cd4fd;
}

.kp-node__name {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 8px;
}

.kp-node__meter {
  display: flex;
  align-items: center;
  gap: 8px;
}

.meter-track {
  flex: 1;
  height: 5px;
  border-radius: 999px;
  background: #131d2a;
  overflow: hidden;
}

.meter-fill {
  height: 100%;
  border-radius: 999px;
}

.meter-val {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
}

.kp-node__jump {
  margin-top: 7px;
  width: 100%;
  padding: 4px 6px;
  border-radius: 6px;
  border: 1px solid rgba(56, 189, 248, 0.28);
  background: rgba(56, 189, 248, 0.08);
  color: #7dd3fc;
  font-size: 11px;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.kp-node__jump:hover {
  background: rgba(56, 189, 248, 0.18);
  border-color: rgba(56, 189, 248, 0.55);
  color: #e0f2fe;
}

:deep(.vue-flow__controls) {
  background: #1c2939;
  border: 1px solid #314863;
  border-radius: 6px;
  box-shadow: 0 4px 12px rgba(4, 10, 20, 0.4);
  overflow: hidden;
}

:deep(.vue-flow__controls-button) {
  background: #1c2939;
  border-bottom: 1px solid #293d54;
  fill: #b4c7da;
  color: #b4c7da;
}

:deep(.vue-flow__controls-button:hover) {
  background: #25364a;
  fill: #38bdf8;
  color: #38bdf8;
}
</style>
