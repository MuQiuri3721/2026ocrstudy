<script lang="ts" setup>
import { cn } from "@inspira-ui/plugins";
import { computed, onBeforeUnmount, onMounted, ref, toRefs } from "vue";

interface FlickeringGridProps {
  squareSize?: number;
  gridGap?: number;
  flickerChance?: number;
  color?: string;
  width?: number;
  height?: number;
  class?: string;
  maxOpacity?: number;
}

const props = withDefaults(defineProps<FlickeringGridProps>(), {
  squareSize: 4,
  gridGap: 6,
  flickerChance: 0.3,
  color: "rgb(0, 0, 0)",
  maxOpacity: 0.3,
});

const { squareSize, gridGap, flickerChance, color, maxOpacity, width, height } = toRefs(props);

const containerRef = ref<HTMLDivElement>();
const canvasRef = ref<HTMLCanvasElement>();
const context = ref<CanvasRenderingContext2D>();

const isInView = ref(false);
const canvasSize = ref({ width: 0, height: 0 });

const computedColor = computed(() => {
  if (!context.value) return "rgba(255, 0, 0,";

  const hex = color.value.replace(/^#/, "");
  const bigint = Number.parseInt(hex, 16);
  const r = (bigint >> 16) & 255;
  const g = (bigint >> 8) & 255;
  const b = bigint & 255;
  return `rgba(${r}, ${g}, ${b},`;
});

function setupCanvas(
  canvas: HTMLCanvasElement,
  w: number,
  h: number,
): {
  cols: number;
  rows: number;
  squares: Float32Array;
  dpr: number;
} {
  // 装饰性栅格不需要 HiDPI：按 1x 画，省下的是整屏像素填充与合成面积
  const dpr = 1;
  canvas.width = Math.round(w * dpr);
  canvas.height = Math.round(h * dpr);
  canvas.style.width = `${w}px`;
  canvas.style.height = `${h}px`;

  const cols = Math.floor(w / (squareSize.value + gridGap.value));
  const rows = Math.floor(h / (squareSize.value + gridGap.value));

  const squares = new Float32Array(cols * rows);
  for (let i = 0; i < squares.length; i++) {
    squares[i] = Math.random() * maxOpacity.value;
  }
  return { cols, rows, squares, dpr };
}

/** 只记录本帧真正跳变的格子，避免每帧重绘整屏 1 万多个小方块。 */
function updateSquares(squares: Float32Array, deltaTime: number, changed: number[]) {
  changed.length = 0;
  const threshold = flickerChance.value * deltaTime;
  for (let i = 0; i < squares.length; i++) {
    if (Math.random() < threshold) {
      squares[i] = Math.random() * maxOpacity.value;
      changed.push(i);
    }
  }
}

function paintCell(
  ctx: CanvasRenderingContext2D,
  index: number,
  rows: number,
  squares: Float32Array,
  step: number,
  size: number,
  prefix: string,
) {
  const col = Math.floor(index / rows);
  const row = index % rows;
  const x = col * step;
  const y = row * step;
  ctx.clearRect(x, y, size, size);
  ctx.fillStyle = `${prefix}${squares[index]})`;
  ctx.fillRect(x, y, size, size);
}

function drawGrid(
  ctx: CanvasRenderingContext2D,
  w: number,
  h: number,
  cols: number,
  rows: number,
  squares: Float32Array,
  dpr: number,
  changed: number[],
  full: boolean,
) {
  const step = (squareSize.value + gridGap.value) * dpr;
  const size = squareSize.value * dpr;
  const prefix = computedColor.value;
  if (!full) {
    for (let k = 0; k < changed.length; k++) {
      paintCell(ctx, changed[k], rows, squares, step, size, prefix);
    }
    return;
  }
  ctx.clearRect(0, 0, w, h);
  for (let i = 0; i < cols; i++) {
    const x = i * step;
    const baseIdx = i * rows;
    for (let j = 0; j < rows; j++) {
      ctx.fillStyle = `${prefix}${squares[baseIdx + j]})`;
      ctx.fillRect(x, j * step, size, size);
    }
  }
}

const gridParams = ref<ReturnType<typeof setupCanvas>>();

function updateCanvasSize() {
  if (!containerRef.value || !canvasRef.value) return;
  const newWidth = width.value || containerRef.value.clientWidth;
  const newHeight = height.value || containerRef.value.clientHeight;
  if (newWidth <= 0 || newHeight <= 0) return;
  // 尺寸未变时跳过重设画布，避免 ResizeObserver 回调里反复重建缓冲形成循环
  if (gridParams.value && canvasSize.value.width === newWidth && canvasSize.value.height === newHeight) return;

  canvasSize.value = { width: newWidth, height: newHeight };
  gridParams.value = setupCanvas(canvasRef.value, newWidth, newHeight);
  needsFullDraw = true;
}

let animationFrameId: number | null = null;
let resizeObserver: ResizeObserver | undefined;
let intersectionObserver: IntersectionObserver | undefined;
let lastTime = 0;
let isTabVisible = true;
let needsFullDraw = true;
const changedCells: number[] = [];
const FRAME_INTERVAL = 1000 / 24;

function isPageScrolling() {
  return document.documentElement.classList.contains('is-scrolling');
}

function animate(time: number) {
  animationFrameId = null;
  // 滚动期间让出合成线程：固定底纹不重绘，图层可被整体缓存平移
  if (!isInView.value || !isTabVisible || isPageScrolling() || !gridParams.value || !context.value || !canvasRef.value) return;
  animationFrameId = requestAnimationFrame(animate);

  const elapsed = time - lastTime;
  if (lastTime !== 0 && elapsed < FRAME_INTERVAL) return;
  const deltaTime = lastTime === 0 ? 0.04 : Math.min(0.1, elapsed / 1000);
  lastTime = time;

  updateSquares(gridParams.value.squares, deltaTime, changedCells);
  drawGrid(
    context.value,
    canvasRef.value.width,
    canvasRef.value.height,
    gridParams.value.cols,
    gridParams.value.rows,
    gridParams.value.squares,
    gridParams.value.dpr,
    changedCells,
    needsFullDraw,
  );
  needsFullDraw = false;
}

function startLoop() {
  if (animationFrameId !== null || !isInView.value || !isTabVisible) return;
  lastTime = 0;
  animationFrameId = requestAnimationFrame(animate);
}

function stopLoop() {
  if (animationFrameId !== null) {
    cancelAnimationFrame(animationFrameId);
    animationFrameId = null;
  }
}

let scrollIdleTimer = 0;
function handleScroll() {
  stopLoop();
  if (scrollIdleTimer) window.clearTimeout(scrollIdleTimer);
  scrollIdleTimer = window.setTimeout(() => {
    scrollIdleTimer = 0;
    startLoop();
  }, 220);
}

function handleVisibilityChange() {
  isTabVisible = document.visibilityState === "visible";
  if (isTabVisible && isInView.value) startLoop();
  else stopLoop();
}

onMounted(() => {
  if (!canvasRef.value || !containerRef.value) return;
  context.value = canvasRef.value.getContext("2d")!;
  if (!context.value) return;

  updateCanvasSize();

  resizeObserver = new ResizeObserver(() => {
    updateCanvasSize();
  });
  intersectionObserver = new IntersectionObserver(
    ([entry]) => {
      isInView.value = entry.isIntersecting;
      if (isInView.value && isTabVisible) startLoop();
      else stopLoop();
    },
    { threshold: 0 },
  );

  resizeObserver.observe(containerRef.value);
  intersectionObserver.observe(canvasRef.value);
  document.addEventListener("visibilitychange", handleVisibilityChange);
  // 捕获阶段监听，任意滚动容器（主画布 / 页面）都能唤醒暂停的底纹
  window.addEventListener("scroll", handleScroll, { capture: true, passive: true });
  isTabVisible = document.visibilityState === "visible";
});

onBeforeUnmount(() => {
  stopLoop();
  if (scrollIdleTimer) window.clearTimeout(scrollIdleTimer);
  document.removeEventListener("visibilitychange", handleVisibilityChange);
  window.removeEventListener("scroll", handleScroll, { capture: true });
  resizeObserver?.disconnect();
  intersectionObserver?.disconnect();
});
</script>

<template>
  <div
    ref="containerRef"
    :class="cn(`h-full w-full`, props.class)"
  >
    <canvas
      ref="canvasRef"
      class="pointer-events-none"
    />
  </div>
</template>
