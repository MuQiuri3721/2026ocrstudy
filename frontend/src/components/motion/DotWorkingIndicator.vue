<script setup lang="ts">
import { CheckCircle2, AlertTriangle, Loader2 } from 'lucide-vue-next'

withDefaults(
  defineProps<{
    state?: 'idle' | 'working' | 'done' | 'error'
    label?: string
  }>(),
  {
    state: 'idle',
    label: '就绪'
  }
)
</script>

<template>
  <span class="dot-ind" :class="`dot-ind--${state}`">
    <span v-if="state === 'idle' || state === 'working'" class="dot-ind__dots" aria-hidden="true">
      <i /><i /><i />
    </span>
    <CheckCircle2 v-else-if="state === 'done'" :size="13" class="dot-ind__icon" />
    <AlertTriangle v-else :size="13" class="dot-ind__icon" />
    <Loader2 v-if="state === 'working'" :size="12" class="dot-ind__spin" />
    <span class="dot-ind__label">{{ label }}</span>
  </span>
</template>

<style scoped>
.dot-ind {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 99px;
  font-size: 11.5px;
  font-weight: 600;
  border: 1px solid rgba(75, 114, 152, 0.4);
  background: rgba(20, 32, 48, 0.85);
  color: #a9c2dc;
  transition: all 0.28s cubic-bezier(0.22, 1, 0.36, 1);
}

.dot-ind__dots {
  display: inline-flex;
  align-items: center;
  gap: 3px;
}

.dot-ind__dots i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #7390ac;
  display: block;
}

.dot-ind--idle .dot-ind__dots i {
  animation: dot-breathe 2.4s ease-in-out infinite;
}

.dot-ind--idle .dot-ind__dots i:nth-child(2) { animation-delay: 0.3s; }
.dot-ind--idle .dot-ind__dots i:nth-child(3) { animation-delay: 0.6s; }

.dot-ind--working {
  border-color: rgba(75, 163, 227, 0.5);
  background: rgba(25, 52, 80, 0.85);
  color: #8ccbf5;
}

.dot-ind--working .dot-ind__dots i {
  background: #4ba3e3;
  animation: dot-wave 0.9s ease-in-out infinite;
}

.dot-ind--working .dot-ind__dots i:nth-child(2) { animation-delay: 0.16s; }
.dot-ind--working .dot-ind__dots i:nth-child(3) { animation-delay: 0.32s; }

.dot-ind--done {
  border-color: rgba(61, 165, 153, 0.5);
  background: rgba(21, 56, 56, 0.85);
  color: #74d9c8;
}

.dot-ind--error {
  border-color: rgba(217, 107, 118, 0.55);
  background: rgba(66, 28, 36, 0.85);
  color: #f09aa3;
}

.dot-ind__spin {
  animation: spin 1s linear infinite;
}

@keyframes dot-breathe {
  0%, 100% { opacity: 0.4; transform: scale(0.85); }
  50% { opacity: 1; transform: scale(1.1); }
}

@keyframes dot-wave {
  0%, 100% { transform: translateY(0); opacity: 0.5; }
  50% { transform: translateY(-3px); opacity: 1; }
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
