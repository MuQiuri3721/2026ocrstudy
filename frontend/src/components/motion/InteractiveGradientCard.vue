<template>
  <div class="ig-card">
    <div class="ig-ambient" aria-hidden="true" />
    <div class="ig-content">
      <slot />
    </div>
  </div>
</template>

<style scoped>
/* 静态渐变卡：去掉指针跟随光斑与常驻漂移动画，只保留悬停时边界点亮 */
.ig-card {
  position: relative;
  overflow: hidden;
  border-radius: 10px;
  border: 1px solid var(--border-hairline);
  background: linear-gradient(150deg, rgba(28, 41, 57, 0.94) 0%, rgba(20, 30, 43, 0.96) 100%);
  contain: layout style paint;
  transition: border-color 0.2s ease;
}

.ig-card:hover {
  border-color: rgba(75, 163, 227, 0.42);
}

.ig-ambient {
  position: absolute;
  inset: -12%;
  background:
    radial-gradient(circle at 20% 22%, rgba(75, 163, 227, 0.13), transparent 48%),
    radial-gradient(circle at 82% 80%, rgba(61, 165, 153, 0.1), transparent 50%);
  pointer-events: none;
  z-index: 0;
}

.ig-content {
  position: relative;
  z-index: 1;
}
</style>
