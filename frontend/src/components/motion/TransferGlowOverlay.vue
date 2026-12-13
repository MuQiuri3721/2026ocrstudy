<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { CheckCircle2, Sparkles } from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{
    visible: boolean
    stepOneText?: string
    stepTwoText?: string
    detail?: string
    durationMs?: number
  }>(),
  {
    stepOneText: '正在同步状态与校验结果…',
    stepTwoText: '已确认完成',
    detail: '',
    durationMs: 1900
  }
)

const emit = defineEmits<{
  (e: 'done'): void
}>()

const phase = ref<'syncing' | 'confirmed'>('syncing')
const particles = Array.from({ length: 18 }, (_, i) => ({
  id: i,
  left: `${8 + ((i * 19) % 84)}%`,
  delay: `${(i % 6) * 0.12}s`,
  duration: `${1.1 + (i % 4) * 0.25}s`,
  size: `${3 + (i % 3) * 2}px`
}))

let stepTimer: number | null = null
let closeTimer: number | null = null

function clearTimers() {
  if (stepTimer) window.clearTimeout(stepTimer)
  if (closeTimer) window.clearTimeout(closeTimer)
  stepTimer = null
  closeTimer = null
}

watch(
  () => props.visible,
  (val) => {
    clearTimers()
    if (val) {
      phase.value = 'syncing'
      stepTimer = window.setTimeout(() => {
        phase.value = 'confirmed'
      }, Math.min(720, Math.floor(props.durationMs * 0.42)))
      closeTimer = window.setTimeout(() => {
        emit('done')
      }, props.durationMs)
    }
  },
  { immediate: true }
)

onBeforeUnmount(clearTimers)
</script>

<template>
  <Transition name="tg-fade">
    <div v-if="visible" class="tg-overlay" role="status" aria-live="polite">
      <div class="tg-aura" :class="`tg-aura--${phase}`" />
      <div class="tg-particles" aria-hidden="true">
        <span
          v-for="p in particles"
          :key="p.id"
          class="tg-dot"
          :class="{ 'tg-dot--done': phase === 'confirmed' }"
          :style="{
            left: p.left,
            width: p.size,
            height: p.size,
            animationDelay: p.delay,
            animationDuration: p.duration
          }"
        />
      </div>
      <div class="tg-card" :class="`tg-card--${phase}`">
        <div class="tg-icon">
          <Sparkles v-if="phase === 'syncing'" :size="24" class="tg-spin" />
          <CheckCircle2 v-else :size="26" />
        </div>
        <div class="tg-title">
          {{ phase === 'syncing' ? stepOneText : stepTwoText }}
        </div>
        <div v-if="detail" class="tg-detail">{{ detail }}</div>
        <div class="tg-steps">
          <span class="tg-step is-done">01 校验</span>
          <span class="tg-line" :class="{ 'is-filled': phase === 'confirmed' }" />
          <span class="tg-step" :class="{ 'is-done': phase === 'confirmed' }">02 定格</span>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.tg-overlay {
  position: fixed;
  inset: 0;
  z-index: 2200;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(11, 18, 28, 0.56);
  backdrop-filter: blur(8px);
  pointer-events: none;
  overflow: hidden;
}

.tg-aura {
  position: absolute;
  width: 460px;
  height: 240px;
  border-radius: 50%;
  filter: blur(56px);
  transition: background 0.45s ease, transform 0.45s ease;
}

.tg-aura--syncing {
  background: radial-gradient(circle, rgba(75, 163, 227, 0.38), rgba(61, 165, 153, 0.12), transparent 72%);
  transform: scale(0.95);
}

.tg-aura--confirmed {
  background: radial-gradient(circle, rgba(61, 165, 153, 0.44), rgba(75, 163, 227, 0.18), transparent 72%);
  transform: scale(1.1);
}

.tg-particles {
  position: absolute;
  inset: 0;
  overflow: hidden;
}

.tg-dot {
  position: absolute;
  bottom: 24%;
  border-radius: 50%;
  background: #67beff;
  box-shadow: 0 0 10px rgba(103, 190, 255, 0.8);
  opacity: 0;
  animation: tg-rise linear infinite;
}

.tg-dot--done {
  background: #4fd1b5;
  box-shadow: 0 0 12px rgba(79, 209, 181, 0.9);
}

@keyframes tg-rise {
  0% {
    transform: translateY(40px) scale(0.6);
    opacity: 0;
  }
  30% {
    opacity: 0.9;
  }
  100% {
    transform: translateY(-220px) scale(1.1);
    opacity: 0;
  }
}

.tg-card {
  position: relative;
  min-width: 300px;
  max-width: 420px;
  padding: 24px 28px;
  border-radius: 16px;
  background: rgba(20, 31, 45, 0.92);
  border: 1px solid rgba(75, 163, 227, 0.42);
  box-shadow:
    0 20px 50px rgba(0, 0, 0, 0.45),
    0 0 0 1px rgba(130, 198, 250, 0.12) inset;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 10px;
  transition: border-color 0.35s ease, transform 0.35s cubic-bezier(0.22, 1, 0.36, 1);
}

.tg-card--confirmed {
  border-color: rgba(61, 165, 153, 0.6);
  transform: scale(1.02);
}

.tg-icon {
  width: 48px;
  height: 48px;
  border-radius: 14px;
  display: grid;
  place-items: center;
  background: rgba(75, 163, 227, 0.14);
  color: #6bc1ff;
  border: 1px solid rgba(75, 163, 227, 0.3);
  transition: all 0.35s ease;
}

.tg-card--confirmed .tg-icon {
  background: rgba(61, 165, 153, 0.18);
  color: #54d6bc;
  border-color: rgba(61, 165, 153, 0.45);
}

.tg-spin {
  animation: tg-pulse 1.2s ease-in-out infinite;
}

@keyframes tg-pulse {
  0%, 100% { transform: scale(1) rotate(0deg); opacity: 0.85; }
  50% { transform: scale(1.12) rotate(18deg); opacity: 1; }
}

.tg-title {
  font-size: 16px;
  font-weight: 700;
  color: #edf5ff;
  letter-spacing: 0.01em;
}

.tg-detail {
  font-size: 12.5px;
  color: #93acc6;
  line-height: 1.5;
}

.tg-steps {
  margin-top: 4px;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11px;
  color: #7390ac;
}

.tg-step.is-done {
  color: #82d9c6;
  font-weight: 600;
}

.tg-line {
  width: 44px;
  height: 2px;
  border-radius: 99px;
  background: rgba(115, 144, 172, 0.28);
  position: relative;
  overflow: hidden;
}

.tg-line::after {
  content: '';
  position: absolute;
  inset: 0;
  width: 35%;
  background: linear-gradient(90deg, #4ba3e3, #3da599);
  transition: width 0.38s cubic-bezier(0.22, 1, 0.36, 1);
}

.tg-line.is-filled::after {
  width: 100%;
}

.tg-fade-enter-active,
.tg-fade-leave-active {
  transition: opacity 0.28s ease;
}

.tg-fade-enter-from,
.tg-fade-leave-to {
  opacity: 0;
}
</style>
