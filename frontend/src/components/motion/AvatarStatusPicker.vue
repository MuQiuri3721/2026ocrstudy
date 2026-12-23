<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

type StudyStatus = 'sprint' | 'review' | 'deep'

const STORAGE_KEY = 'zhiyue_study_status_v1'
const rootRef = ref<HTMLElement | null>(null)
const open = ref(false)
const status = ref<StudyStatus>('sprint')

const options: Array<{ id: StudyStatus; label: string; color: string }> = [
  { id: 'sprint', label: '专注冲刺', color: '#4BA3E3' },
  { id: 'review', label: '轻松复习', color: '#3DA599' },
  { id: 'deep', label: '深度攻坚', color: '#D4A24C' }
]

const current = () => options.find((o) => o.id === status.value) || options[0]

function pick(id: StudyStatus) {
  status.value = id
  open.value = false
  try {
    localStorage.setItem(STORAGE_KEY, id)
  } catch {
    // ignore quota
  }
}

function onDocClick(e: MouseEvent) {
  if (open.value && rootRef.value && !rootRef.value.contains(e.target as Node)) {
    open.value = false
  }
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && open.value) open.value = false
}

onMounted(() => {
  try {
    const saved = localStorage.getItem(STORAGE_KEY) as StudyStatus | null
    if (saved && options.some((o) => o.id === saved)) {
      status.value = saved
    }
  } catch {
    // ignore
  }
  document.addEventListener('mousedown', onDocClick)
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('mousedown', onDocClick)
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <div ref="rootRef" class="asp-wrap">
    <button
      type="button"
      class="asp-trigger"
      aria-haspopup="menu"
      :aria-expanded="open"
      :title="`当前研学状态：${current().label}（点击切换）`"
      @click="open = !open"
    >
      <span class="asp-dot" :style="{ background: current().color }" />
      <span class="asp-label">{{ current().label }}</span>
    </button>

    <Transition name="asp-pop">
      <div v-if="open" class="asp-menu" role="menu">
        <button
          v-for="opt in options"
          :key="opt.id"
          type="button"
          role="menuitem"
          class="asp-opt"
          :class="{ active: status === opt.id }"
          @click="pick(opt.id)"
        >
          <span class="asp-dot" :style="{ background: opt.color }" />
          <span>{{ opt.label }}</span>
        </button>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.asp-wrap {
  position: relative;
  display: inline-flex;
}

.asp-trigger {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 9px;
  border-radius: 99px;
  border: 1px solid rgba(72, 108, 146, 0.42);
  background: rgba(17, 29, 43, 0.85);
  color: #b7d0e8;
  font-size: 11px;
  font-weight: 500;
  cursor: pointer;
  transition: border-color 0.2s ease, background-color 0.2s ease;
}

.asp-trigger:hover {
  border-color: rgba(75, 163, 227, 0.65);
  color: #eef6ff;
}

.asp-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  box-shadow: 0 0 8px currentColor;
}

.asp-menu {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  z-index: 50;
  min-width: 112px;
  padding: 4px;
  border-radius: 10px;
  background: rgba(16, 26, 39, 0.96);
  border: 1px solid rgba(75, 163, 227, 0.42);
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.45);
  backdrop-filter: blur(10px);
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.asp-opt {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 9px;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: #b7d0e8;
  font-size: 11.5px;
  cursor: pointer;
  text-align: left;
}

.asp-opt:hover,
.asp-opt.active {
  background: rgba(75, 163, 227, 0.18);
  color: #eef6ff;
}

.asp-pop-enter-active,
.asp-pop-leave-active {
  transition: opacity 0.16s ease, transform 0.18s cubic-bezier(0.22, 1, 0.36, 1);
}

.asp-pop-enter-from,
.asp-pop-leave-to {
  opacity: 0;
  transform: translateY(-4px) scale(0.96);
}
</style>
