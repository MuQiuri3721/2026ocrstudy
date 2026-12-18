<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import { BarChart3, Camera, Clock3, Menu, Network } from 'lucide-vue-next'
import { triggerHaptic } from '@/utils/deviceCapabilities'

const route = useRoute()
const router = useRouter()

const emit = defineEmits<{
  openMore: []
}>()

const isActive = (path: string) => route.path === path || route.path.startsWith(`${path}/`)

function navTo(path: string, haptic: 'light' | 'medium' = 'light') {
  triggerHaptic(haptic)
  void router.push(path)
}

function handleMore() {
  triggerHaptic('light')
  emit('openMore')
}
</script>

<template>
  <nav class="mobile-tabbar no-print" aria-label="移动端底部主导航">
    <button
      type="button"
      class="tabbar-item"
      :class="{ active: isActive('/dashboard') }"
      @click="navTo('/dashboard')"
    >
      <BarChart3 :size="20" />
      <span>看板</span>
    </button>

    <button
      type="button"
      class="tabbar-item"
      :class="{ active: isActive('/review') }"
      @click="navTo('/review')"
    >
      <Clock3 :size="20" />
      <span>复习</span>
    </button>

    <button
      type="button"
      class="tabbar-fab-slot"
      :class="{ active: isActive('/upload') }"
      aria-label="拍照上传试卷"
      @click="navTo('/upload', 'medium')"
    >
      <span class="tabbar-fab" :class="{ active: isActive('/upload') }">
        <Camera :size="22" />
      </span>
      <span class="tabbar-fab-label" :class="{ active: isActive('/upload') }">拍卷</span>
    </button>

    <button
      type="button"
      class="tabbar-item"
      :class="{ active: isActive('/knowledge') }"
      @click="navTo('/knowledge')"
    >
      <Network :size="20" />
      <span>知识</span>
    </button>

    <button type="button" class="tabbar-item" @click="handleMore">
      <Menu :size="20" />
      <span>更多</span>
    </button>
  </nav>
</template>

<style scoped>
.mobile-tabbar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 45;
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  align-items: end;
  height: calc(64px + env(safe-area-inset-bottom, 0px));
  padding: 6px 6px calc(6px + env(safe-area-inset-bottom, 0px));
  background: rgba(12, 20, 32, 0.94);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  border-top: 1px solid rgba(56, 189, 248, 0.14);
  box-shadow: 0 -6px 22px rgba(3, 8, 16, 0.42);
}

.tabbar-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  min-height: 46px;
  border: none;
  background: transparent;
  color: var(--ink-muted, #94a3b8);
  font-size: 11px;
  font-weight: 500;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition: color 0.16s ease, transform 0.12s ease;
}

.tabbar-item:active {
  transform: scale(0.94);
}

.tabbar-item.active {
  color: #38bdf8;
  font-weight: 600;
}

.tabbar-fab-slot {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-end;
  position: relative;
  margin-top: -22px;
  padding: 0;
  border: none;
  background: transparent;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}

.tabbar-fab {
  width: 50px;
  height: 50px;
  border-radius: 999px;
  border: 2px solid rgba(224, 242, 254, 0.55);
  background: linear-gradient(160deg, #38bdf8 0%, #1d64b8 100%);
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.35),
    0 0 0 3px rgba(14, 23, 38, 0.96),
    0 0 0 4.5px rgba(56, 189, 248, 0.35),
    0 8px 18px rgba(3, 12, 26, 0.55);
  -webkit-tap-highlight-color: transparent;
  transition: transform 0.15s ease, box-shadow 0.2s ease, border-color 0.2s ease;
}

.tabbar-fab:active {
  transform: scale(0.93);
}

.tabbar-fab.active {
  border-color: #e0f2fe;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.42),
    0 0 0 3px rgba(14, 23, 38, 0.96),
    0 0 0 4.5px #38bdf8,
    0 8px 18px rgba(3, 12, 26, 0.55);
}

.tabbar-fab-label {
  margin-top: 3px;
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-muted, #94a3b8);
}

.tabbar-fab-label.active {
  color: #38bdf8;
}

/* 横屏手机收紧底部栏高度，留出更大阅读与解题空间 */
@media (max-height: 460px) {
  .mobile-tabbar {
    height: calc(48px + env(safe-area-inset-bottom, 0px));
    padding: 3px 6px calc(3px + env(safe-area-inset-bottom, 0px));
  }

  .tabbar-item {
    min-height: 38px;
    flex-direction: row;
    gap: 5px;
  }

  .tabbar-fab-slot {
    margin-top: -10px;
  }

  .tabbar-fab {
    width: 40px;
    height: 40px;
  }

  .tabbar-fab-label {
    display: none;
  }
}
</style>
