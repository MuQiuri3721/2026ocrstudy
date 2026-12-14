<script setup lang="ts">
import type { HTMLAttributes } from "vue";
import { cn } from "@inspira-ui/plugins";
import { computed, onBeforeUnmount, ref } from "vue";

const props = withDefaults(
  defineProps<{
    class?: HTMLAttributes["class"];
    slotClass?: HTMLAttributes["class"];
    gradientSize?: number;
    gradientColor?: string;
    gradientOpacity?: number;
  }>(),
  {
    class: "",
    slotClass: "",
    gradientSize: 200,
    gradientColor: "#262626",
    gradientOpacity: 0.8,
  },
);

const spotRef = ref<HTMLDivElement | null>(null);
const hovered = ref(false);
let cachedRect: DOMRect | null = null;
let pendingX = 0;
let pendingY = 0;
let rafId: number | null = null;

function flushPosition() {
  rafId = null;
  const el = spotRef.value;
  if (!el) return;
  const half = props.gradientSize;
  el.style.transform = `translate3d(${(pendingX - half).toFixed(1)}px, ${(pendingY - half).toFixed(1)}px, 0)`;
}

function handlePointerEnter(e: PointerEvent) {
  cachedRect = (e.currentTarget as HTMLElement).getBoundingClientRect();
  hovered.value = true;
  pendingX = e.clientX - cachedRect.left;
  pendingY = e.clientY - cachedRect.top;
  flushPosition();
}

function handlePointerMove(e: PointerEvent) {
  if (!cachedRect) {
    cachedRect = (e.currentTarget as HTMLElement).getBoundingClientRect();
  }
  pendingX = e.clientX - cachedRect.left;
  pendingY = e.clientY - cachedRect.top;
  if (rafId === null) {
    rafId = requestAnimationFrame(flushPosition);
  }
}

function handlePointerLeave() {
  hovered.value = false;
  cachedRect = null;
  if (rafId !== null) {
    cancelAnimationFrame(rafId);
    rafId = null;
  }
}

onBeforeUnmount(() => {
  if (rafId !== null) cancelAnimationFrame(rafId);
});

const spotStaticStyle = computed(() => {
  const diameter = props.gradientSize * 2;
  return {
    width: `${diameter}px`,
    height: `${diameter}px`,
    background: `radial-gradient(circle, ${props.gradientColor} 0%, rgba(0, 0, 0, 0) 70%)`,
    opacity: hovered.value ? props.gradientOpacity : 0,
  };
});
</script>

<template>
  <div
    :class="
      cn(
        `group relative flex size-full overflow-hidden rounded-xl border bg-neutral-100 text-black dark:bg-neutral-900 dark:text-white`,
        $props.class,
      )
    "
    @pointerenter="handlePointerEnter"
    @pointermove="handlePointerMove"
    @pointerleave="handlePointerLeave"
  >
    <div :class="cn(`relative z-10`, props.slotClass)">
      <slot />
    </div>
    <div
      ref="spotRef"
      class="pointer-events-none absolute top-0 left-0 rounded-full transition-opacity duration-300 will-change-transform"
      :style="spotStaticStyle"
    />
  </div>
</template>
