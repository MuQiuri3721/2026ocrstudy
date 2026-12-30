<script setup lang="ts">
import { useRouter } from 'vue-router'
import { BookMarked, Brain, ChevronRight, Layers, LogOut, MessageSquare, ShieldCheck, Wifi, WifiOff } from 'lucide-vue-next'
import MobileBottomSheet from './MobileBottomSheet.vue'
import { useSubjectStore } from '@/stores/subject'

const subjectStore = useSubjectStore()

defineProps<{
  open: boolean
  demoMode: boolean
  nickname: string
  activeSubjectLabel: string
}>()

const emit = defineEmits<{
  'update:open': [val: boolean]
  openCatalog: []
  openAudit: []
  toggleMode: []
  logout: []
}>()

const router = useRouter()

function go(path: string) {
  emit('update:open', false)
  void router.push(path)
}

function onLogout() {
  emit('logout')
  emit('update:open', false)
}
</script>

<template>
  <MobileBottomSheet :open="open" title="更多研学工具与设置" @update:open="emit('update:open', $event)">
    <div class="sheet-user">
      <div class="sheet-avatar">{{ (nickname || '学').slice(0, 1) }}</div>
      <div class="sheet-user-meta">
        <strong>{{ nickname || '演示学生' }}</strong>
        <span>当前学科：{{ activeSubjectLabel }}</span>
      </div>
      <span class="mode-pill" :class="{ live: !demoMode }">
        {{ demoMode ? '离线演示' : '实时后端' }}
      </span>
    </div>

    <div class="sheet-group">
      <button type="button" class="sheet-row" @click="go('/chat')">
        <MessageSquare :size="18" class="sheet-icon" />
        <span class="sheet-label">AI 学科对话（苏格拉底辅导）</span>
        <ChevronRight :size="16" class="sheet-arrow" />
      </button>
      <button type="button" class="sheet-row" @click="go('/history')">
        <BookMarked :size="18" class="sheet-icon" />
        <span class="sheet-label">历史试卷台账</span>
        <ChevronRight :size="16" class="sheet-arrow" />
      </button>
      <button type="button" class="sheet-row" @click="go('/profile')">
        <Brain :size="18" class="sheet-icon" />
        <span class="sheet-label">个人认知画像与成长报告</span>
        <ChevronRight :size="16" class="sheet-arrow" />
      </button>
    </div>

    <div class="sheet-group">
      <button type="button" class="sheet-row" @click="emit('update:open', false); emit('openCatalog')">
        <Layers :size="18" class="sheet-icon" />
        <span class="sheet-label">切换学科知识包（{{ subjectStore.packs.length }} 学科）</span>
        <ChevronRight :size="16" class="sheet-arrow" />
      </button>
      <button type="button" class="sheet-row" @click="emit('update:open', false); emit('openAudit')">
        <ShieldCheck :size="18" class="sheet-icon" />
        <span class="sheet-label">评测与防幻觉审计</span>
        <ChevronRight :size="16" class="sheet-arrow" />
      </button>
      <button type="button" class="sheet-row" @click="emit('toggleMode')">
        <Wifi v-if="!demoMode" :size="18" class="sheet-icon" />
        <WifiOff v-else :size="18" class="sheet-icon" />
        <span class="sheet-label">{{ demoMode ? '切换到实时后端 (/api)' : '切换到离线演示模式' }}</span>
        <ChevronRight :size="16" class="sheet-arrow" />
      </button>
    </div>

    <button type="button" class="sheet-logout" @click="onLogout">
      <LogOut :size="16" />
      <span>退出当前账号</span>
    </button>
  </MobileBottomSheet>
</template>

<style scoped>
.sheet-user {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  background: rgba(15, 25, 38, 0.9);
  border: 1px solid rgba(46, 67, 92, 0.85);
}

.sheet-avatar {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: linear-gradient(135deg, #2f94ea 0%, #1d64b8 100%);
  color: #ffffff;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.sheet-user-meta {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.sheet-user-meta strong {
  font-size: 13.5px;
  color: #f1f5f9;
}

.sheet-user-meta span {
  font-size: 11.5px;
  color: #94a3b8;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mode-pill {
  font-size: 11px;
  padding: 3px 8px;
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.14);
  color: #94a3b8;
}

.mode-pill.live {
  background: rgba(45, 212, 191, 0.14);
  color: #2dd4bf;
}

.sheet-group {
  display: flex;
  flex-direction: column;
  border-radius: 12px;
  overflow: hidden;
  background: rgba(15, 25, 38, 0.85);
  border: 1px solid rgba(46, 67, 92, 0.78);
}

.sheet-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 13px 12px;
  border: none;
  border-bottom: 1px solid rgba(46, 67, 92, 0.45);
  background: transparent;
  color: #e2e8f0;
  font-size: 13.5px;
  text-align: left;
  cursor: pointer;
}

.sheet-row:last-child {
  border-bottom: none;
}

.sheet-row:active {
  background: rgba(56, 189, 248, 0.08);
}

.sheet-icon {
  color: #38bdf8;
  flex-shrink: 0;
}

.sheet-label {
  flex: 1;
  min-width: 0;
}

.sheet-arrow {
  color: #64748b;
  flex-shrink: 0;
}

.sheet-logout {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  min-height: 44px;
  border-radius: 12px;
  border: 1px solid rgba(244, 63, 94, 0.35);
  background: rgba(244, 63, 94, 0.08);
  color: #fda4af;
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
}
</style>
