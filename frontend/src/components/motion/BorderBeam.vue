<script setup lang="ts">
withDefaults(
  defineProps<{
    duration?: number
    colorFrom?: string
    colorTo?: string
    borderWidth?: number
  }>(),
  {
    duration: 6,
    colorFrom: '#38BDF8',
    colorTo: '#2DD4BF',
    borderWidth: 1.5
  }
)
</script>

<template>
  <span
    class="border-beam"
    aria-hidden="true"
    :style="{
      '--beam-duration': `${duration}s`,
      '--beam-from': colorFrom,
      '--beam-to': colorTo,
      '--beam-width': `${borderWidth}px`
    }"
  />
</template>

<style scoped>
@property --beam-angle {
  syntax: '<angle>';
  initial-value: 0deg;
  inherits: false;
}

.border-beam {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  padding: var(--beam-width, 1.5px);
  pointer-events: none;
  z-index: 2;
  background: conic-gradient(
    from var(--beam-angle),
    transparent 0deg,
    transparent 275deg,
    var(--beam-from, #38bdf8) 318deg,
    var(--beam-to, #2dd4bf) 344deg,
    transparent 360deg
  );
  -webkit-mask:
    linear-gradient(#000 0 0) content-box,
    linear-gradient(#000 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
  animation: beamSpin var(--beam-duration, 6s) linear infinite;
}

@keyframes beamSpin {
  from {
    --beam-angle: 0deg;
  }
  to {
    --beam-angle: 360deg;
  }
}

@media (prefers-reduced-motion: reduce) {
  .border-beam {
    animation: none;
    opacity: 0.45;
  }
}
</style>
