<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { TransitionPresets, useTransition } from '@vueuse/core'

const props = withDefaults(
  defineProps<{
    value: number
    decimals?: number
    duration?: number
    prefix?: string
    suffix?: string
    locale?: boolean
  }>(),
  {
    decimals: 0,
    duration: 720,
    prefix: '',
    suffix: '',
    locale: false
  }
)

const initial = Number.isFinite(props.value) ? props.value : 0
const source = ref(initial)

const output = useTransition(source, {
  duration: props.duration,
  transition: TransitionPresets.easeOutCubic
})

watch(
  () => props.value,
  (val) => {
    const next = Number.isFinite(val) ? val : 0
    if (next !== source.value) {
      source.value = next
    }
  }
)

const formatted = computed(() => {
  const n = output.value
  if (props.locale) {
    return n.toLocaleString('zh-CN', {
      minimumFractionDigits: props.decimals,
      maximumFractionDigits: props.decimals
    })
  }
  return n.toFixed(props.decimals)
})
</script>

<template>
  <span class="num-tabular">{{ prefix }}{{ formatted }}{{ suffix }}</span>
</template>
