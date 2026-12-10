<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

withDefaults(defineProps<{ compact?: boolean }>(), { compact: false })

const WIDE_FRAMES = [
  ['·   ~~~~~~~~~~   ·', '    /\\        ≈', '≈≈ /  \\__ ≈≈≈≈≈≈'],
  ['  ·  ~~~~~~~~~~~~', '     /\\       ≈≈', '≈≈≈ /  \\__ ≈≈≈≈≈'],
  ['·    ~~~~~~~~~  ·', '   /\\         ≈≈', '≈≈≈≈ /  \\__ ≈≈≈≈']
]

const COMPACT_FRAMES = ['≈ · ≈ · ≈', '· ≈ · ≈ ·', '≈ ≈ · ≈ ≈', '· ≈ ≈ · ≈']

const index = ref(0)
let timer: number | undefined

onMounted(() => {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
  timer = window.setInterval(() => {
    index.value = (index.value + 1) % WIDE_FRAMES.length
  }, 460)
})

onBeforeUnmount(() => {
  if (timer) window.clearInterval(timer)
})
</script>

<template>
  <pre v-if="compact" class="ascii-wave ascii-wave--compact" aria-hidden="true">{{ COMPACT_FRAMES[index % COMPACT_FRAMES.length] }}</pre>
  <pre v-else class="ascii-wave" aria-hidden="true">{{ WIDE_FRAMES[index].join('\n') }}</pre>
</template>

<style scoped>
.ascii-wave {
  margin: 0;
  font-family: var(--font-mono);
  font-size: 11px;
  line-height: 1.5;
  letter-spacing: 0.02em;
  color: var(--ink-subtle);
  user-select: none;
  white-space: pre;
}

.ascii-wave--compact {
  font-size: 12px;
  color: var(--ink-muted);
}
</style>
