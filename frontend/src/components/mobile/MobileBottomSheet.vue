<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { X } from 'lucide-vue-next'

const props = defineProps<{
  open: boolean
  title?: string
}>()

const emit = defineEmits<{
  'update:open': [val: boolean]
}>()

const dragY = ref(0)
const dragging = ref(false)
let startY = 0

function close() {
  dragY.value = 0
  dragging.value = false
  emit('update:open', false)
}

function onHandlePointerDown(e: PointerEvent) {
  dragging.value = true
  startY = e.clientY
  dragY.value = 0
  ;(e.currentTarget as HTMLElement | null)?.setPointerCapture?.(e.pointerId)
}

function onHandlePointerMove(e: PointerEvent) {
  if (!dragging.value) return
  dragY.value = Math.max(0, e.clientY - startY)
}

function onHandlePointerUp() {
  if (!dragging.value) return
  const shouldClose = dragY.value > 72
  dragging.value = false
  dragY.value = 0
  if (shouldClose) emit('update:open', false)
}

function onKeydown(e: KeyboardEvent) {
  if (props.open && e.key === 'Escape') close()
}

watch(
  () => props.open,
  (val) => {
    if (!val) {
      dragY.value = 0
      dragging.value = false
    }
  }
)

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <Transition name="m-sheet-fade">
      <div v-if="open" class="m-sheet-overlay" @click="close" />
    </Transition>
    <Transition name="m-sheet-up">
      <section
        v-if="open"
        role="dialog"
        aria-modal="true"
        class="m-sheet-panel"
        :style="
          dragY > 0
            ? { transform: `translateY(${dragY}px)`, transition: dragging ? 'none' : undefined }
            : undefined
        "
      >
        <div
          class="m-sheet-handle-zone"
          @pointerdown="onHandlePointerDown"
          @pointermove="onHandlePointerMove"
          @pointerup="onHandlePointerUp"
          @pointercancel="onHandlePointerUp"
        >
          <div class="m-sheet-handle" />
        </div>
        <div class="m-sheet-header">
          <h3 v-if="title" class="m-sheet-title">{{ title }}</h3>
          <span v-else />
          <button type="button" class="m-sheet-close" aria-label="关闭抽屉" @click="close">
            <X :size="16" />
          </button>
        </div>
        <slot />
      </section>
    </Transition>
  </Teleport>
</template>

<style scoped>
.m-sheet-overlay {
  position: fixed;
  inset: 0;
  z-index: 60;
  background: rgba(6, 11, 18, 0.65);
  backdrop-filter: blur(3px);
}

.m-sheet-panel {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 61;
  box-sizing: border-box;
  background: #101b2b;
  border-top: 1px solid rgba(56, 189, 248, 0.22);
  border-radius: 18px 18px 0 0;
  padding: 6px 16px calc(18px + env(safe-area-inset-bottom, 0px));
  max-height: min(82dvh, calc(100dvh - 56px));
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
  color: #e2e8f0;
  box-shadow: 0 -12px 36px rgba(0, 0, 0, 0.45);
  transition: transform 0.16s cubic-bezier(0.22, 1, 0.36, 1);
}

.m-sheet-handle-zone {
  padding: 6px 0 4px;
  touch-action: none;
  cursor: grab;
}

.m-sheet-handle {
  width: 40px;
  height: 4px;
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.42);
  margin: 0 auto;
}

.m-sheet-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.m-sheet-title {
  margin: 0;
  font-size: 14.5px;
  font-weight: 600;
  color: #f8fafc;
}

.m-sheet-close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  min-width: 34px;
  min-height: 34px;
  border-radius: 999px;
  border: 1px solid rgba(148, 163, 184, 0.25);
  background: rgba(15, 25, 38, 0.85);
  color: #cbd5e1;
  cursor: pointer;
}

.m-sheet-fade-enter-active,
.m-sheet-fade-leave-active {
  transition: opacity 0.2s ease;
}

.m-sheet-fade-enter-from,
.m-sheet-fade-leave-to {
  opacity: 0;
}

.m-sheet-up-enter-active,
.m-sheet-up-leave-active {
  transition: transform 0.16s cubic-bezier(0.22, 1, 0.36, 1);
}

.m-sheet-up-enter-from,
.m-sheet-up-leave-to {
  transform: translateY(100%);
}
</style>
