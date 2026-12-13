<script setup lang="ts">
</script>

<template>
  <div class="fluted-glass" aria-hidden="true">
    <div class="fluid-layer">
      <span class="fluid-fold fold-1" />
      <span class="fluid-fold fold-2" />
      <span class="fluid-fold fold-3" />
    </div>
    <div class="glass-ribs" />
    <div class="glass-vignette" />
  </div>
</template>

<style scoped>
.fluted-glass {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
  z-index: 0;
  background: #101a27;
}

.fluid-layer {
  position: absolute;
  inset: -20%;
  filter: blur(56px) saturate(1.25);
}

.fluid-fold {
  position: absolute;
  border-radius: 46% 54% 62% 38% / 44% 58% 42% 56%;
  will-change: transform;
}

.fold-1 {
  width: 68%;
  height: 76%;
  left: -8%;
  top: -10%;
  background: radial-gradient(circle at 42% 45%, rgba(47, 148, 234, 0.56), rgba(29, 78, 216, 0.24) 55%, transparent 74%);
  animation: foldDrift1 16s ease-in-out infinite alternate;
}

.fold-2 {
  width: 62%;
  height: 70%;
  right: -12%;
  bottom: -14%;
  background: radial-gradient(circle at 55% 50%, rgba(56, 189, 248, 0.44), rgba(45, 212, 191, 0.2) 55%, transparent 74%);
  animation: foldDrift2 20s ease-in-out infinite alternate;
}

.fold-3 {
  width: 52%;
  height: 58%;
  left: 24%;
  top: 26%;
  background: radial-gradient(circle at 50% 50%, rgba(129, 140, 248, 0.26), rgba(30, 64, 175, 0.16) 58%, transparent 75%);
  animation: foldDrift3 24s ease-in-out infinite alternate;
}

/* 竖向长虹玻璃棱纹折射层 */
.glass-ribs {
  position: absolute;
  inset: 0;
  background-image: repeating-linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.055) 0px,
    rgba(255, 255, 255, 0.012) 4px,
    rgba(8, 15, 25, 0.24) 11px,
    rgba(56, 189, 248, 0.05) 18px,
    rgba(255, 255, 255, 0.045) 22px
  );
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}

.glass-vignette {
  position: absolute;
  inset: 0;
  background: linear-gradient(155deg, rgba(16, 26, 39, 0.34) 0%, rgba(16, 26, 39, 0.62) 100%);
}

@keyframes foldDrift1 {
  0% {
    transform: translate3d(0, 0, 0) rotate(0deg) scale(1);
  }
  100% {
    transform: translate3d(14%, 10%, 0) rotate(16deg) scale(1.14);
  }
}

@keyframes foldDrift2 {
  0% {
    transform: translate3d(0, 0, 0) rotate(0deg) scale(1);
  }
  100% {
    transform: translate3d(-15%, -12%, 0) rotate(-18deg) scale(1.12);
  }
}

@keyframes foldDrift3 {
  0% {
    transform: translate3d(0, 0, 0) scale(0.95);
  }
  100% {
    transform: translate3d(8%, -10%, 0) scale(1.18);
  }
}

@media (prefers-reduced-motion: reduce) {
  .fluid-fold {
    animation: none !important;
  }
}
</style>
