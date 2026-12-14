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
  >
    <span class="border-beam__rotor" />
  </span>
</template>

<style scoped>
/* Full 4-side orbiting BorderBeam using pure GPU-composited transform: rotate() (rasterized ONCE, 0 main-thread repaint) */
.border-beam {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  padding: var(--beam-width, 1.5px);
  pointer-events: none;
  overflow: hidden;
  z-index: 2;
  contain: strict;
  -webkit-mask:
    linear-gradient(#000 0 0) content-box,
    linear-gradient(#000 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
}

.border-beam__rotor {
  position: absolute;
  top: 50%;
  left: 50%;
  width: 220%;
  aspect-ratio: 1;
  background: conic-gradient(
    from 0deg,
    transparent 0deg,
    transparent 275deg,
    var(--beam-from, #38bdf8) 318deg,
    var(--beam-to, #2dd4bf) 344deg,
    transparent 360deg
  );
  will-change: transform;
  transform: translate3d(-50%, -50%, 0) rotate(0deg);
  animation: beamRotorSpin var(--beam-duration, 6s) linear infinite;
}

@keyframes beamRotorSpin {
  from {
    transform: translate3d(-50%, -50%, 0) rotate(0deg);
  }
  to {
    transform: translate3d(-50%, -50%, 0) rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .border-beam__rotor {
    animation: none;
    opacity: 0.45;
  }
}
</style>
