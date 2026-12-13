<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Check, ShieldCheck } from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{
    modelValue: string
    length?: number
    error?: boolean
    verified?: boolean
  }>(),
  {
    length: 6,
    error: false,
    verified: false
  }
)

const emit = defineEmits<{
  (e: 'update:modelValue', val: string): void
  (e: 'complete', val: string): void
}>()

const inputs = ref<HTMLInputElement[]>([])
const focused = ref(false)
const shaking = ref(false)
let shakeTimer: number | null = null
const digits = computed(() => {
  const clean = (props.modelValue || '').replace(/\D/g, '').slice(0, props.length)
  return Array.from({ length: props.length }, (_, i) => clean[i] || '')
})
const isComplete = computed(() => digits.value.every((d) => d !== ''))
const isExpanded = computed(() => focused.value || (props.modelValue || '').length > 0)

watch(
  () => props.error,
  (val) => {
    if (val) {
      shaking.value = true
      if (shakeTimer) window.clearTimeout(shakeTimer)
      shakeTimer = window.setTimeout(() => {
        shaking.value = false
      }, 480)
    }
  }
)

onBeforeUnmount(() => {
  if (shakeTimer) window.clearTimeout(shakeTimer)
})

function updateAt(index: number, char: string) {
  const next = [...digits.value]
  next[index] = char
  const joined = next.join('')
  emit('update:modelValue', joined)
  if (joined.length === props.length) {
    emit('complete', joined)
  }
}

function onInput(idx: number, e: Event) {
  const target = e.target as HTMLInputElement
  const raw = target.value.replace(/\D/g, '')
  if (!raw) {
    updateAt(idx, '')
    return
  }
  if (raw.length > 1) {
    const pasted = raw.slice(0, props.length)
    emit('update:modelValue', pasted)
    const nextIdx = Math.min(pasted.length, props.length - 1)
    inputs.value[nextIdx]?.focus()
    if (pasted.length === props.length) emit('complete', pasted)
    return
  }
  updateAt(idx, raw[0])
  if (idx < props.length - 1) {
    inputs.value[idx + 1]?.focus()
  }
}

function onKeydown(idx: number, e: KeyboardEvent) {
  if (e.key === 'Backspace' && !digits.value[idx] && idx > 0) {
    inputs.value[idx - 1]?.focus()
  } else if (e.key === 'ArrowLeft' && idx > 0) {
    inputs.value[idx - 1]?.focus()
  } else if (e.key === 'ArrowRight' && idx < props.length - 1) {
    inputs.value[idx + 1]?.focus()
  }
}

function onPaste(e: ClipboardEvent) {
  e.preventDefault()
  const text = (e.clipboardData?.getData('text') || '').replace(/\D/g, '').slice(0, props.length)
  if (!text) return
  emit('update:modelValue', text)
  const nextIdx = Math.min(text.length, props.length - 1)
  inputs.value[nextIdx]?.focus()
  if (text.length === props.length) emit('complete', text)
}

function focusFirstEmpty() {
  const idx = digits.value.findIndex((d) => !d)
  inputs.value[idx === -1 ? props.length - 1 : idx]?.focus()
}
</script>

<template>
  <div
    class="otp-capsule"
    :class="{
      'is-expanded': isExpanded,
      'is-complete': isComplete || verified,
      'is-error': error || shaking
    }"
    @click="focusFirstEmpty"
  >
    <div class="otp-lead" aria-hidden="true">
      <Check v-if="isComplete || verified" :size="14" class="otp-ok-icon" />
      <ShieldCheck v-else :size="14" />
    </div>

    <div class="otp-cells" :style="{ gridTemplateColumns: `repeat(${length}, 1fr)` }" @paste="onPaste">
      <input
        v-for="(digit, idx) in digits"
        :key="idx"
        :ref="(el) => { if (el) inputs[idx] = el as HTMLInputElement }"
        class="otp-cell num-tabular"
        :class="{ 'has-val': !!digit }"
        type="text"
        inputmode="numeric"
        maxlength="1"
        autocomplete="one-time-code"
        :aria-label="`验证码第 ${idx + 1} 位`"
        :placeholder="isExpanded ? '·' : ''"
        :value="digit"
        @focus="focused = true"
        @blur="focused = false"
        @input="onInput(idx, $event)"
        @keydown="onKeydown(idx, $event)"
      />
    </div>

    <span class="otp-status">
      {{ verified || isComplete ? '已就绪' : `${length} 位` }}
    </span>
  </div>
</template>

<style scoped>
.otp-capsule {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 10px;
  border-radius: 12px;
  background: rgba(15, 24, 36, 0.85);
  border: 1px solid rgba(64, 96, 130, 0.52);
  transition:
    border-color 0.25s ease,
    box-shadow 0.28s cubic-bezier(0.22, 1, 0.36, 1),
    background-color 0.25s ease;
  cursor: text;
}

.otp-capsule.is-expanded {
  border-color: rgba(75, 163, 227, 0.7);
  box-shadow: 0 0 0 3px rgba(75, 163, 227, 0.14);
  background: rgba(17, 29, 44, 0.96);
}

.otp-capsule.is-complete {
  border-color: rgba(61, 165, 153, 0.72);
  box-shadow: 0 0 0 3px rgba(61, 165, 153, 0.14);
}

.otp-capsule.is-error {
  border-color: rgba(217, 107, 118, 0.82);
  box-shadow: 0 0 0 3px rgba(217, 107, 118, 0.16);
  animation: otp-shake 0.42s cubic-bezier(0.36, 0.07, 0.19, 0.97);
}

.otp-lead {
  width: 24px;
  height: 24px;
  border-radius: 7px;
  display: grid;
  place-items: center;
  background: rgba(75, 163, 227, 0.12);
  color: #7cc4f5;
  flex-shrink: 0;
  transition: all 0.25s ease;
}

.otp-capsule.is-complete .otp-lead {
  background: rgba(61, 165, 153, 0.22);
  color: #5eead4;
}

.otp-cells {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 6px;
  flex: 1;
}

.otp-cell {
  width: 100%;
  height: 32px;
  border-radius: 7px;
  border: 1px solid rgba(73, 104, 138, 0.4);
  background: rgba(25, 39, 57, 0.72);
  color: #eef6ff;
  font-size: 15px;
  font-weight: 700;
  text-align: center;
  outline: none;
  transition:
    transform 0.22s cubic-bezier(0.22, 1, 0.36, 1),
    border-color 0.2s ease,
    background-color 0.2s ease;
}

.otp-cell:focus {
  border-color: #4ba3e3;
  background: rgba(34, 56, 82, 0.95);
  transform: translateY(-1px) scale(1.04);
}

.otp-cell.has-val {
  border-color: rgba(75, 163, 227, 0.55);
  background: rgba(30, 52, 78, 0.88);
}

.otp-capsule.is-complete .otp-cell.has-val {
  border-color: rgba(61, 165, 153, 0.58);
  color: #9ff3e4;
}

.otp-status {
  font-size: 11px;
  font-weight: 600;
  color: #7e9bb8;
  white-space: nowrap;
  padding-left: 2px;
}

.otp-capsule.is-complete .otp-status {
  color: #63d8c4;
}

@keyframes otp-shake {
  15%, 85% { transform: translateX(-2px); }
  30%, 70% { transform: translateX(4px); }
  45%, 55% { transform: translateX(-4px); }
}
</style>
