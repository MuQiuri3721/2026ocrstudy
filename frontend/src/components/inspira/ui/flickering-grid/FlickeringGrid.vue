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
  const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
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

function updateSquares(squares: Float32Array, deltaTime: number) {
  const threshold = flickerChance.value * deltaTime;
  for (let i = 0; i < squares.length; i++) {
    if (Math.random() < threshold) {
      squares[i] = Math.random() * maxOpacity.value;
    }
  }
}

function drawGrid(
  ctx: CanvasRenderingContext2D,
  w: number,
  h: number,
  cols: number,
  rows: number,
  squares: Float32Array,
  dpr: number,
) {
  ctx.clearRect(0, 0, w, h);
  const step = (squareSize.value + gridGap.value) * dpr;
  const size = squareSize.value * dpr;
  const prefix = computedColor.value;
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

  canvasSize.value = { width: newWidth, height: newHeight };
  gridParams.value = setupCanvas(canvasRef.value, newWidth, newHeight);
}

let animationFrameId: number | null = null;
let resizeObserver: ResizeObserver | undefined;
let intersectionObserver: IntersectionObserver | undefined;
let lastTime = 0;
let isTabVisible = true;
const FRAME_INTERVAL = 1000 / 24;

function animate(time: number) {
  animationFrameId = null;
  if (!isInView.value || !isTabVisible || !gridParams.value || !context.value || !canvasRef.value) return;
  animationFrameId = requestAnimationFrame(animate);

  const elapsed = time - lastTime;
  if (lastTime !== 0 && elapsed < FRAME_INTERVAL) return;
  const deltaTime = lastTime === 0 ? 0.04 : Math.min(0.1, elapsed / 1000);
  lastTime = time;

  updateSquares(gridParams.value.squares, deltaTime);
  drawGrid(
    context.value,
    canvasRef.value.width,
    canvasRef.value.height,
    gridParams.value.cols,
    gridParams.value.rows,
    gridParams.value.squares,
    gridParams.value.dpr,
  );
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
  isTabVisible = document.visibilityState === "visible";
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
    :class="cn(`h-full w-full`, props.class)"
  >
    <canvas
      ref="canvasRef"
      class="pointer-events-none"
      :width="canvasSize.width"
      :height="canvasSize.height"
    />
  </div>
</template>
