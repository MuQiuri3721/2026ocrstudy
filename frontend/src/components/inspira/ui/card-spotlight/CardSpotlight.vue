<script setup lang="ts">
import type { HTMLAttributes } from "vue";
import { cn } from "@inspira-ui/plugins";

/*
 * 性能收敛：原实现监听 pointermove，每帧重算 getBoundingClientRect 并位移
 * 大尺寸径向渐变层；看板 4 张卡片同时使用时会造成悬停/滚动明显掉帧，
 * 且聚光过亮导致主次不清。默认关闭（gradientOpacity=0）并移除指针监听，
 * 需要静态光斑时可显式传 gradientOpacity。
 */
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
    gradientOpacity: 0,
  },
);
</script>

<template>
  <div
    :class="
      cn(
        `group relative flex size-full overflow-hidden rounded-xl border bg-neutral-100 text-black dark:bg-neutral-900 dark:text-white`,
        $props.class,
      )
    "
  >
    <div :class="cn(`relative z-10`, props.slotClass)">
      <slot />
    </div>
  </div>
</template>
