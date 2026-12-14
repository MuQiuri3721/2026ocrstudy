<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";

interface Props {
  background?: string;
  particleColor?: string;
  minSize?: number;
  maxSize?: number;
  speed?: number;
  particleDensity?: number;
}

interface Particle {
  x: number;
  y: number;
  size: number;
  opacity: number;
  vx: number;
  vy: number;
  phase: number;
  phaseSpeed: number;
}

const props = withDefaults(defineProps<Props>(), {
  background: "#0d47a1",
  particleColor: "#ffffff",
  minSize: 1,
  maxSize: 3,
  speed: 4,
  particleDensity: 120,
});

const containerRef = ref<HTMLDivElement | null>(null);
const canvasRef = ref<HTMLCanvasElement | null>(null);

// 非响应式粒子数组，避免 60fps 每帧触发 Vue Proxy 分配与 GC 抖动
let particles: Particle[] = [];
let ctx: CanvasRenderingContext2D | null = null;
let cssWidth = 0;
let cssHeight = 0;
let rafId: number | null = null;
let lastFrameTime = 0;
let isVisible = true;
let isInView = true;
let resizeObserver: ResizeObserver | undefined;
let intersectionObserver: IntersectionObserver | undefined;

const FRAME_INTERVAL = 1000 / 30;

function resizeCanvas() {
  if (!canvasRef.value || !containerRef.value) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
  const rect = containerRef.value.getBoundingClientRect();
  cssWidth = Math.max(1, rect.width);
  cssHeight = Math.max(1, rect.height);

  canvasRef.value.width = Math.round(cssWidth * dpr);
  canvasRef.value.height = Math.round(cssHeight * dpr);

  if (ctx) {
    // 使用 setTransform 重置矩阵，避免多次 resize 叠加 scale 及双重 DPR 偏移
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
}

function generateParticles(): void {
  const count = props.particleDensity;
  const list: Particle[] = new Array(count);
  const baseSpeed = 0.05;

  for (let i = 0; i < count; i++) {
    const speedVariance = Math.random() * 0.3 + 0.7;
    list[i] = {
      x: Math.random() * 100,
      y: Math.random() * 100,
      size: Math.random() * (props.maxSize - props.minSize) + props.minSize,
      opacity: Math.random() * 0.5 + 0.3,
      vx: (Math.random() - 0.5) * baseSpeed * speedVariance * props.speed,
      vy: ((Math.random() - 0.5) * baseSpeed - baseSpeed * 0.3) * speedVariance * props.speed,
      phase: Math.random() * Math.PI * 2,
      phaseSpeed: 0.03,
    };
  }
  particles = list;
}

function tick(now: number) {
  rafId = null;
  if (!isVisible || !isInView || !ctx || !canvasRef.value) return;
  rafId = requestAnimationFrame(tick);

  if (now - lastFrameTime < FRAME_INTERVAL) return;
  lastFrameTime = now;

  ctx.clearRect(0, 0, cssWidth, cssHeight);
  const color = props.particleColor;

  for (let i = 0; i < particles.length; i++) {
    const p = particles[i];
    p.x += p.vx;
    p.y += p.vy;
    if (p.x < -2) p.x = 102;
    else if (p.x > 102) p.x = -2;
    if (p.y < -2) p.y = 102;
    else if (p.y > 102) p.y = -2;

    p.phase = (p.phase + p.phaseSpeed) % (Math.PI * 2);
    const opacity = 0.3 + (Math.sin(p.phase) * 0.3 + 0.3);

    ctx.beginPath();
    ctx.arc((p.x * cssWidth) / 100, (p.y * cssHeight) / 100, p.size, 0, Math.PI * 2);
    ctx.fillStyle = `${color}${Math.floor(opacity * 255).toString(16).padStart(2, "0")}`;
    ctx.fill();
  }
}

function startLoop() {
  if (rafId !== null || !isVisible || !isInView) return;
  lastFrameTime = 0;
  rafId = requestAnimationFrame(tick);
}

function stopLoop() {
  if (rafId !== null) {
    cancelAnimationFrame(rafId);
    rafId = null;
  }
}

function handleVisibilityChange() {
  isVisible = document.visibilityState === "visible";
  if (isVisible && isInView) startLoop();
  else stopLoop();
}

onMounted(() => {
  if (!canvasRef.value || !containerRef.value) return;
  ctx = canvasRef.value.getContext("2d");
  resizeCanvas();
  generateParticles();

  resizeObserver = new ResizeObserver(resizeCanvas);
  resizeObserver.observe(containerRef.value);

  intersectionObserver = new IntersectionObserver(
    ([entry]) => {
      isInView = entry.isIntersecting;
      if (isInView && isVisible) startLoop();
      else stopLoop();
    },
    { threshold: 0 },
  );
  intersectionObserver.observe(containerRef.value);

  document.addEventListener("visibilitychange", handleVisibilityChange);
  isVisible = document.visibilityState === "visible";
  startLoop();
});

onBeforeUnmount(() => {
  stopLoop();
  document.removeEventListener("visibilitychange", handleVisibilityChange);
  resizeObserver?.disconnect();
  intersectionObserver?.disconnect();
});
</script>

<template>
  <div
    ref="containerRef"
    class="relative size-full overflow-hidden will-change-transform"
    :style="{ background }"
  >
    <canvas
      ref="canvasRef"
      class="absolute inset-0 size-full"
    />
  </div>
</template>
