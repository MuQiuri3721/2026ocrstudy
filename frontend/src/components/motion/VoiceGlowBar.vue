<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import { Mic, MicOff } from 'lucide-vue-next'
import { toast } from 'vue-sonner'

const emit = defineEmits<{
  (e: 'transcript', text: string): void
}>()

const listening = ref(false)
const level = ref(0.25)
let simTimer: number | null = null
let recognition: any = null

function stopVoice() {
  listening.value = false
  if (simTimer) {
    window.clearInterval(simTimer)
    simTimer = null
  }
  try {
    recognition?.stop()
  } catch {
    // ignore
  }
  recognition = null
  level.value = 0.2
}

function toggleVoice() {
  if (listening.value) {
    stopVoice()
    return
  }

  listening.value = true
  simTimer = window.setInterval(() => {
    level.value = 0.28 + Math.random() * 0.72
  }, 140)

  const SpeechRecognitionCtor =
    (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition

  if (SpeechRecognitionCtor) {
    try {
      recognition = new SpeechRecognitionCtor()
      recognition.lang = 'zh-CN'
      recognition.interimResults = false
      recognition.maxAlternatives = 1
      recognition.onresult = (e: any) => {
        const text = e?.results?.[0]?.[0]?.transcript || ''
        if (text) emit('transcript', text)
        stopVoice()
      }
      recognition.onerror = () => {
        toast.info('未检测到麦克风权限，已保持流光待机演示')
      }
      recognition.onend = () => {
        if (listening.value) stopVoice()
      }
      recognition.start()
      return
    } catch {
      // fallback to visual demo mode
    }
  }
  toast.info('已开启语音流光监听（当前浏览器无原生语音识别，再点一次结束）')
}

onBeforeUnmount(stopVoice)
</script>

<template>
  <div class="voice-wrap">
    <button
      type="button"
      class="voice-btn"
      :class="{ 'is-listening': listening }"
      :title="listening ? '点击停止语音提问' : '语音提问（流光收音）'"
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
        :style="{ '--v-level': level }"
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
