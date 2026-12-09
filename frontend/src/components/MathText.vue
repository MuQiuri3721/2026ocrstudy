<script setup lang="ts">
import { computed } from 'vue'
import { renderMathHtml } from '@/utils/mathRender'

const props = withDefaults(
  defineProps<{
    content: string
    block?: boolean
  }>(),
  { block: false }
)

const renderedHtml = computed(() => renderMathHtml(props.content))
</script>

<template>
  <component :is="block ? 'div' : 'span'" class="math-text" v-html="renderedHtml" />
</template>

<style scoped>
.math-text {
  word-break: break-word;
  line-height: 1.75;
}
.math-text :deep(strong) {
  font-weight: 600;
  color: var(--ink-primary);
}
</style>
