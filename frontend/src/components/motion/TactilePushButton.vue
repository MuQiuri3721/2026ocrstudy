<script setup lang="ts">
withDefaults(
  defineProps<{
    tone?: 'coral' | 'ochre' | 'blue' | 'teal'
    disabled?: boolean
  }>(),
  {
    tone: 'blue',
    disabled: false
  }
)
</script>

<template>
  <button type="button" class="tactile-btn" :class="`tone-${tone}`" :disabled="disabled">
    <span class="tactile-face">
      <slot />
    </span>
  </button>
</template>

<style scoped>
.tactile-btn {
  position: relative;
  width: 100%;
  padding: 0;
  border: none;
  border-radius: 12px;
  background: transparent;
  cursor: pointer;
  outline: none;
  user-select: none;
  padding-bottom: 4px;
  transition: filter 0.16s ease;
}

.tactile-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.tactile-face {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
  width: 100%;
  padding: 11px 13px;
  border-radius: 11px;
  border: 1px solid rgba(82, 118, 154, 0.42);
  background: rgba(23, 36, 53, 0.96);
  color: #edf6ff;
  transform: translateY(0);
  transition:
    transform 0.12s cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 0.12s ease,
    border-color 0.18s ease;
}

.tactile-face :deep(.rate-title) {
  color: #edf6ff;
  font-weight: 600;
}

.tactile-face :deep(.rate-hint) {
  color: #93acc6;
}

.tactile-btn:hover:not(:disabled) .tactile-face {
  transform: translateY(-1px);
}

.tactile-btn:active:not(:disabled) .tactile-face {
  transform: translateY(3px);
}

.tone-coral .tactile-face {
  border-color: rgba(217, 107, 118, 0.5);
  box-shadow: 0 4px 0 rgba(124, 42, 52, 0.85);
}
.tone-coral:active:not(:disabled) .tactile-face {
  box-shadow: 0 1px 0 rgba(124, 42, 52, 0.85);
}

.tone-ochre .tactile-face {
  border-color: rgba(212, 162, 76, 0.5);
  box-shadow: 0 4px 0 rgba(118, 86, 30, 0.85);
}
.tone-ochre:active:not(:disabled) .tactile-face {
  box-shadow: 0 1px 0 rgba(118, 86, 30, 0.85);
}

.tone-blue .tactile-face {
  border-color: rgba(75, 163, 227, 0.52);
  box-shadow: 0 4px 0 rgba(29, 78, 122, 0.9);
}
.tone-blue:active:not(:disabled) .tactile-face {
  box-shadow: 0 1px 0 rgba(29, 78, 122, 0.9);
}

.tone-teal .tactile-face {
  border-color: rgba(61, 165, 153, 0.52);
  box-shadow: 0 4px 0 rgba(24, 84, 78, 0.9);
}
.tone-teal:active:not(:disabled) .tactile-face {
  box-shadow: 0 1px 0 rgba(24, 84, 78, 0.9);
}
</style>
