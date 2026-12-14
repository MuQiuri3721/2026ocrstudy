<script setup lang="ts">
withDefaults(
  defineProps<{
    duration?: number
    colorFrom?: string
    colorTo?: string
    borderWidth?: number
  }>(),
  {
    duration: 8,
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
  >
    <span class="border-beam__runner" />
  </span>
</template>

<style scoped>
/* Pure GPU-composited top-edge sheen runner (zero @property conic-gradient repaint storm) */
.border-beam {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  pointer-events: none;
  overflow: hidden;
  z-index: 2;
  contain: strict;
}

.border-beam__runner {
  position: absolute;
  top: 0;
  left: -40%;
  width: 40%;
  height: var(--beam-width, 1.5px);
  background: linear-gradient(
    90deg,
    transparent 0%,
    var(--beam-from, #38bdf8) 50%,
    var(--beam-to, #2dd4bf) 82%,
    transparent 100%
  );
  opacity: 0.78;
  will-change: transform;
  animation: beamGlide var(--beam-duration, 8s) cubic-bezier(0.4, 0, 0.2, 1) infinite;
}

@keyframes beamGlide {
  0% {
    transform: translate3d(0, 0, 0);
    opacity: 0;
  }
  12% {
    opacity: 0.85;
  }
  88% {
    opacity: 0.85;
  }
  100% {
    transform: translate3d(350%, 0, 0);
    opacity: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .border-beam__runner {
    animation: none;
    left: 20%;
    opacity: 0.4;
  }
}
</style>
