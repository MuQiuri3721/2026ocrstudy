<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { Highlighter, Trash2 } from 'lucide-vue-next'

interface HighlightSwatch {
  id: string
  name: string
  bg: string
  border: string
  text: string
}

interface SavedMark {
  id: string
  excerpt: string
  colorId: string
  bg: string
}

const swatches: HighlightSwatch[] = [
  { id: 'sky', name: '冰川蓝', bg: 'rgba(75, 163, 227, 0.34)', border: '#4ba3e3', text: '#eef7ff' },
  { id: 'teal', name: '海渊青', bg: 'rgba(61, 165, 153, 0.34)', border: '#3da599', text: '#e8fffb' },
  { id: 'ochre', name: '琥珀金', bg: 'rgba(212, 162, 76, 0.34)', border: '#d4a24c', text: '#fff8e6' },
  { id: 'coral', name: '警示红', bg: 'rgba(217, 107, 118, 0.34)', border: '#d96b76', text: '#fff0f2' },
  { id: 'indigo', name: '群青紫', bg: 'rgba(129, 140, 248, 0.34)', border: '#818cf8', text: '#f1f2ff' },
  { id: 'mint', name: '薄荷绿', bg: 'rgba(52, 211, 153, 0.32)', border: '#34d399', text: '#ecfdf5' },
  { id: 'amber', name: '暖橘黄', bg: 'rgba(251, 146, 60, 0.32)', border: '#fb923c', text: '#fff7ed' },
  { id: 'rose', name: '玫瑰粉', bg: 'rgba(244, 114, 182, 0.32)', border: '#f472b6', text: '#fdf2f8' },
  { id: 'slate', name: '银灰注', bg: 'rgba(148, 163, 184, 0.32)', border: '#94a3b8', text: '#f8fafc' }
]

const rootRef = ref<HTMLElement | null>(null)
const toolbarOpen = ref(false)
const toolbarPos = ref({ x: 0, y: 0 })
const savedMarks = ref<SavedMark[]>([])
let pendingRange: Range | null = null
let pulseTimer: number | null = null

function onMouseUp() {
  const sel = window.getSelection()
  if (!sel || sel.isCollapsed || !rootRef.value) {
    toolbarOpen.value = false
    pendingRange = null
    return
  }
  const text = sel.toString().trim()
  if (!text) {
    toolbarOpen.value = false
    return
  }
  const range = sel.getRangeAt(0)
  if (!rootRef.value.contains(range.commonAncestorContainer)) {
    toolbarOpen.value = false
    return
  }
  pendingRange = range.cloneRange()
  const rect = range.getBoundingClientRect()
  const hostRect = rootRef.value.getBoundingClientRect()
  toolbarPos.value = {
    x: Math.max(12, Math.min(hostRect.width - 260, rect.left - hostRect.left + rect.width / 2 - 120)),
    y: Math.max(0, rect.top - hostRect.top - 44)
  }
  toolbarOpen.value = true
}

function applyHighlight(sw: HighlightSwatch) {
  if (!pendingRange || !rootRef.value) return
  const excerpt = pendingRange.toString().trim()
  if (!excerpt) return
  const markId = `hl-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`
  try {
    const walker = document.createTreeWalker(
      pendingRange.commonAncestorContainer.nodeType === Node.TEXT_NODE
        ? pendingRange.commonAncestorContainer.parentNode || rootRef.value
        : pendingRange.commonAncestorContainer,
      NodeFilter.SHOW_TEXT
    )
    const textNodes: Text[] = []
    let cur = walker.nextNode()
    while (cur) {
      if (cur.nodeType === Node.TEXT_NODE && pendingRange.intersectsNode(cur) && (cur.nodeValue || '').trim()) {
        textNodes.push(cur as Text)
      }
      cur = walker.nextNode()
    }
    if (!textNodes.length && pendingRange.startContainer.nodeType === Node.TEXT_NODE) {
      textNodes.push(pendingRange.startContainer as Text)
    }
    for (const node of textNodes) {
      const startOffset = node === pendingRange.startContainer ? pendingRange.startOffset : 0
      const endOffset = node === pendingRange.endContainer ? pendingRange.endOffset : (node.nodeValue?.length ?? 0)
      if (endOffset <= startOffset) continue
      const sub = document.createRange()
      sub.setStart(node, startOffset)
      sub.setEnd(node, endOffset)
      const mark = document.createElement('mark')
      mark.className = 'notes-hl-mark'
      mark.dataset.hlId = markId
      mark.style.background = sw.bg
      mark.style.borderBottom = `1.5px solid ${sw.border}`
      mark.style.color = sw.text
      mark.style.borderRadius = '3px'
      mark.style.padding = '0 2px'
      sub.surroundContents(mark)
    }
  } catch {
    // Fallback if range spans complex MathJax/KaTeX nodes
  }
  savedMarks.value = [
    {
      id: markId,
      excerpt: excerpt.length > 18 ? `${excerpt.slice(0, 18)}…` : excerpt,
      colorId: sw.id,
      bg: sw.border
    },
    ...savedMarks.value
  ].slice(0, 8)

  window.getSelection()?.removeAllRanges()
  toolbarOpen.value = false
  pendingRange = null
}

function jumpToMark(id: string) {
  if (!rootRef.value) return
  const el = rootRef.value.querySelector(`[data-hl-id="${id}"]`) as HTMLElement | null
  if (!el) return
  el.scrollIntoView({ behavior: 'smooth', block: 'center' })
  el.classList.add('notes-hl-pulse')
  if (pulseTimer) window.clearTimeout(pulseTimer)
  pulseTimer = window.setTimeout(() => el.classList.remove('notes-hl-pulse'), 900)
}

function clearMarks() {
  if (rootRef.value) {
    rootRef.value.querySelectorAll('mark.notes-hl-mark').forEach((m) => {
      const parent = m.parentNode
      if (!parent) return
      while (m.firstChild) parent.insertBefore(m.firstChild, m)
      parent.removeChild(m)
    })
  }
  savedMarks.value = []
}

function onDocClick(e: MouseEvent) {
  if (!rootRef.value?.contains(e.target as Node)) {
    toolbarOpen.value = false
  }
}

onMounted(() => document.addEventListener('mousedown', onDocClick))
onBeforeUnmount(() => {
  document.removeEventListener('mousedown', onDocClick)
  if (pulseTimer) window.clearTimeout(pulseTimer)
})
</script>

<template>
  <div ref="rootRef" class="notes-hl-host" @mouseup="onMouseUp">
    <div v-if="savedMarks.length" class="notes-hl-jumpbar">
      <span class="jump-label"><Highlighter :size="12" />已标色 ({{ savedMarks.length }})</span>
      <div class="jump-chips">
        <button
          v-for="m in savedMarks"
          :key="m.id"
          type="button"
          class="jump-chip"
          @click="jumpToMark(m.id)"
        >
          <i class="jump-dot" :style="{ background: m.bg }" />
          <span>{{ m.excerpt }}</span>
        </button>
      </div>
      <button type="button" class="jump-clear" title="清除标注" @click="clearMarks">
        <Trash2 :size="12" />
      </button>
    </div>

    <Transition name="hl-pop">
      <div
        v-if="toolbarOpen"
        class="notes-hl-bar"
        :style="{ left: `${toolbarPos.x}px`, top: `${toolbarPos.y}px` }"
        @mousedown.prevent
      >
        <Highlighter :size="13" class="bar-icon" />
        <button
          v-for="sw in swatches"
          :key="sw.id"
          type="button"
          class="sw-btn"
          :title="sw.name"
          :aria-label="`使用${sw.name}荧光笔高亮`"
          :style="{ background: sw.border }"
          @click="applyHighlight(sw)"
        />
      </div>
    </Transition>

    <slot />
  </div>
</template>

<style scoped>
.notes-hl-host {
  position: relative;
}

.notes-hl-bar {
  position: absolute;
  z-index: 40;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  border-radius: 99px;
  background: rgba(15, 25, 39, 0.94);
  border: 1px solid rgba(90, 152, 206, 0.55);
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.45);
  backdrop-filter: blur(12px);
}

.bar-icon {
  color: #8ccbf5;
  margin-right: 2px;
}

.sw-btn {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 1.5px solid rgba(255, 255, 255, 0.35);
  cursor: pointer;
  transition: transform 0.16s ease, box-shadow 0.16s ease;
}

.sw-btn:hover {
  transform: scale(1.24);
  box-shadow: 0 0 8px rgba(255, 255, 255, 0.45);
}

.notes-hl-jumpbar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  padding: 5px 9px;
  border-radius: 8px;
  background: rgba(18, 30, 46, 0.72);
  border: 1px solid rgba(64, 96, 130, 0.35);
  flex-wrap: wrap;
}

.jump-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  font-weight: 600;
  color: #8ab4d8;
}

.jump-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  flex: 1;
}

.jump-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 7px;
  border-radius: 99px;
  border: 1px solid rgba(72, 106, 140, 0.4);
  background: rgba(24, 38, 56, 0.85);
  color: #c8daec;
  font-size: 11px;
  cursor: pointer;
}

.jump-chip:hover {
  border-color: rgba(75, 163, 227, 0.65);
  color: #eef6ff;
}

.jump-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

.jump-clear {
  border: none;
  background: transparent;
  color: #7c99b5;
  cursor: pointer;
  padding: 2px 4px;
}

.jump-clear:hover {
  color: #f09aa3;
}

:deep(.notes-hl-pulse) {
  animation: hl-flash 0.85s ease;
}

@keyframes hl-flash {
  0%, 100% { box-shadow: 0 0 0 0 rgba(75, 163, 227, 0); }
  40% { box-shadow: 0 0 0 4px rgba(75, 163, 227, 0.55); }
}

.hl-pop-enter-active,
.hl-pop-leave-active {
  transition: opacity 0.16s ease, transform 0.18s cubic-bezier(0.22, 1, 0.36, 1);
}

.hl-pop-enter-from,
.hl-pop-leave-to {
  opacity: 0;
  transform: translateY(6px) scale(0.95);
}
</style>
