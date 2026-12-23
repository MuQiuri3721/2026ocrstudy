<script setup lang="ts">
import { onBeforeUnmount, onDeactivated } from 'vue'
import { Mic, MicOff } from 'lucide-vue-next'
import { toast } from 'vue-sonner'
import { useVoiceRecognition } from '@/composables/useVoiceRecognition'

const emit = defineEmits<{
  (e: 'transcript', text: string): void
}>()

const { supported, listening, start, stop: stopVoice } = useVoiceRecognition(
  (text) => emit('transcript', text),
  (message) => toast.error(message)
)

function toggleVoice() {
  if (!supported) {
    toast.info('当前浏览器不支持语音识别，请直接打字提问')
    return
  }
  if (listening.value) {
    stopVoice()
    return
  }

  start()
}

onBeforeUnmount(stopVoice)
onDeactivated(stopVoice)
</script>

<template>
  <div class="voice-wrap">
    <button
      type="button"
      class="voice-btn"
      :class="{ 'is-listening': listening, 'is-unsupported': !supported }"
      :title="!supported ? '当前浏览器不支持语音识别，请使用文字输入' : listening ? '点击停止语音提问' : '语音提问'"
      @click="toggleVoice"
    >
      <MicOff v-if="listening" :size="14" />
      <Mic v-else :size="14" />
      <span>{{ listening ? '收音中…' : '语音' }}</span>
    </button>

    <Transition name="vg-fade">
      <div
        v-if="listening"
        class="voice-glow-edge"
        :style="{ '--v-level': 0.5 }"
        aria-hidden="true"
      />
    </Transition>
  </div>
</template>

<style scoped>
.voice-wrap {
  position: relative;
  display: inline-flex;
  align-items: center;
}

.voice-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 10px;
  border-radius: 8px;
  border: 1px solid rgba(72, 108, 146, 0.48);
  background: rgba(20, 32, 48, 0.85);
  color: #a9c2dc;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.22s ease;
}

.voice-btn:hover {
  border-color: rgba(75, 163, 227, 0.65);
  color: #eef6ff;
}

.voice-btn.is-listening {
  border-color: rgba(94, 234, 212, 0.72);
  background: rgba(22, 62, 68, 0.9);
  color: #8af3e1;
  box-shadow: 0 0 14px rgba(61, 165, 153, 0.35);
}

.voice-glow-edge {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  height: calc(24px + var(--v-level, 0.4) * 34px);
  pointer-events: none;
  z-index: 1800;
  background: radial-gradient(
    ellipse 62% 100% at 50% 100%,
    rgba(75, 163, 227, 0.48),
    rgba(61, 165, 153, 0.26) 48%,
    transparent 76%
  );
  filter: blur(10px);
  transition: height 0.14s ease-out;
}

.vg-fade-enter-active,
.vg-fade-leave-active {
  transition: opacity 0.25s ease;
}

.vg-fade-enter-from,
.vg-fade-leave-to {
  opacity: 0;
}
</style>
