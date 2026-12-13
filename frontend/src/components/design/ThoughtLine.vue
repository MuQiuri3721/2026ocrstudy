<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Check, Sparkles } from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{
    label?: string
    doneLabel?: string
    steps?: string[]
    working?: boolean
    fontSize?: number
    collapsible?: boolean
    showTimer?: boolean
  }>(),
  {
    label: '正在想…',
    doneLabel: '',
    steps: () => [],
    working: true,
    fontSize: 13,
    collapsible: true,
    showTimer: true
  }
)

const ds = ref(0) // 十分之一秒
const elapsed = ref(0)
const open = ref(true)
let timer: number | undefined

const fmt = (d: number) =>
  d < 600 ? `${(d / 10).toFixed(1)}s` : `${Math.floor(d / 600)}m ${((d % 600) / 10).toFixed(1)}s`

const doneText = computed(() => props.doneLabel || (props.showTimer ? '想了' : '完成'))
const hasTrace = computed(() => props.steps.length > 0)
const toggle = computed(() => hasTrace.value && props.collapsible)

const tick = () => {
  ds.value = Math.round((performance.now() - elapsed.value) / 100) / 10 * 10
}
const start = () => {
  window.clearInterval(timer)
  elapsed.value = performance.now()
  ds.value = 0
  timer = window.setInterval(() => {
    ds.value = Math.floor((performance.now() - elapsed.value) / 100)
  }, 100)
}

watch(
  () => props.working,
  (w) => {
    if (w) {
      start()
      if (props.collapsible) open.value = true
    } else {
      window.clearInterval(timer)
      if (props.collapsible) open.value = false
    }
  },
  { immediate: true }
)

onBeforeUnmount(() => window.clearInterval(timer))
</script>

<template>
  <div
    class="tl"
    :data-working="working ? '' : undefined"
    :data-open="open && hasTrace ? '' : undefined"
    :style="{ '--tl-font': `${fontSize}px` }"
  >
    <component
      :is="collapsible ? 'button' : 'div'"
      class="tl__head"
      :data-toggle="toggle ? '' : undefined"
      @click="toggle && (open = !open)"
    >
      <span class="tl__glyph" aria-hidden="true">
        <Sparkles :size="14" :stroke-width="2" />
      </span>

      <span class="tl__stack">
        <span class="tl__text" :data-active="working ? '' : undefined">
          <span class="tl__breath" :data-shimmer="working ? '' : undefined">{{ label }}</span>
        </span>
        <span class="tl__text tl__text--done" :data-active="working ? undefined : ''">{{ doneText }}</span>
      </span>

      <span v-if="showTimer" class="tl__timer" :data-done="working ? undefined : ''">{{ fmt(ds) }}</span>
    </component>

    <div v-if="hasTrace" class="tl__trace" :data-open="open ? '' : undefined">
      <div class="tl__fold">
        <div class="tl__steps">
          <div
            v-for="(text, i) in steps"
            :key="text + i"
            class="tl__step"
            :data-done="!working || i < steps.length - 1 ? '' : undefined"
          >
            <span class="tl__mark" aria-hidden="true">
              <Check v-if="!working || i < steps.length - 1" :size="11" :stroke-width="2.6" />
              <i v-else class="tl__pulse" />
            </span>
            <span class="tl__step-text">{{ text }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tl {
  --tl-ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  --tl-ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
  display: inline-flex;
  flex-direction: column;
  align-items: flex-start;
  color: inherit;
  font-size: var(--tl-font, 13px);
  line-height: 1.2;
}

.tl__head {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 0.34em;
  margin: 0;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  outline: none;
  cursor: default;
}

.tl__head[data-toggle] {
  cursor: pointer;
}

.tl__glyph {
  display: inline-flex;
  align-items: center;
  color: #e8433b;
  animation: tl-breath 1.6s var(--tl-ease-in-out) infinite;
}

.tl[data-working=''] .tl__glyph {
  animation-play-state: running;
}

.tl:not([data-working]) .tl__glyph {
  animation: none;
  opacity: 0.55;
}

@keyframes tl-breath {
  0%,
  100% {
    opacity: 0.55;
    transform: scale(0.96);
  }

  50% {
    opacity: 1;
    transform: scale(1.04);
  }
}

.tl__stack {
  display: inline-grid;
}

.tl__text {
  grid-area: 1 / 1;
  width: max-content;
  opacity: 0;
  filter: blur(2px);
  transition:
    opacity 0.35s var(--tl-ease-out),
    filter 0.35s var(--tl-ease-out);
}

.tl__text[data-active] {
  opacity: 1;
  filter: blur(0);
}

.tl__text--done[data-active] {
  opacity: 0.7;
}

.tl__breath {
  display: inline-block;
}

.tl[data-working=''] .tl__breath[data-shimmer] {
  background: linear-gradient(100deg, rgba(243, 239, 230, 0.42) 30%, #f3efe6 50%, rgba(243, 239, 230, 0.42) 70%);
  background-size: 250% 100%;
  background-position: 125% 0;
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  -webkit-text-fill-color: transparent;
  animation: tl-shimmer 1.8s linear infinite;
}

@keyframes tl-shimmer {
  to {
    background-position: -125% 0;
  }
}

.tl__timer {
  font-variant-numeric: tabular-nums;
  opacity: 0.5;
  transition: opacity 0.35s ease;
}

.tl__timer[data-done] {
  opacity: 0.72;
}

.tl__trace {
  display: grid;
  grid-template-rows: 0fr;
  width: 0;
  min-width: 100%;
  transition: grid-template-rows 0.35s var(--tl-ease-out);
}

.tl__trace[data-open] {
  grid-template-rows: 1fr;
}

.tl__fold {
  min-height: 0;
  overflow: hidden;
}

.tl__steps {
  display: flex;
  flex-direction: column;
  gap: 0.42em;
  width: max-content;
  padding: 0.6em 0 0.15em 1.5em;
  font-size: 0.88em;
}

.tl__step {
  display: flex;
  align-items: center;
  gap: 0.5em;
}

.tl__mark {
  display: inline-grid;
  place-items: center;
  width: 1em;
  height: 1em;
  opacity: 0.55;
}

.tl__pulse {
  width: 0.38em;
  height: 0.38em;
  border-radius: 50%;
  background: currentColor;
  animation: tl-pulse 1.6s var(--tl-ease-in-out) infinite;
}

@keyframes tl-pulse {
  0%,
  100% {
    opacity: 0.5;
  }

  50% {
    opacity: 1;
  }
}

.tl__step[data-done] .tl__step-text {
  opacity: 0.52;
}

@media (prefers-reduced-motion: reduce) {
  .tl__text {
    filter: none !important;
    transition: opacity 0.35s ease;
  }

  .tl__glyph,
  .tl[data-working=''] .tl__breath[data-shimmer] {
    animation: none;
  }

  .tl[data-working=''] .tl__breath[data-shimmer] {
    -webkit-text-fill-color: currentColor;
    color: inherit;
    background: none;
  }
}
</style>
