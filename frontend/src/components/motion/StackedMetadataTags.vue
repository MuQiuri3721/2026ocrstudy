<script setup lang="ts">
export interface MetadataTagItem {
  label: string
  tone?: 'blue' | 'teal' | 'ochre' | 'coral' | 'muted'
}

withDefaults(
  defineProps<{
    tags: MetadataTagItem[]
    expanded?: boolean
  }>(),
  {
    expanded: false
  }
)
</script>

<template>
  <div class="stacked-tags" :class="{ 'is-expanded': expanded }">
    <span
      v-for="(tag, idx) in tags"
      :key="`${tag.label}-${idx}`"
      class="stacked-tag"
      :class="`tone-${tag.tone || 'muted'}`"
      :style="{ '--tag-i': idx }"
    >
      {{ tag.label }}
    </span>
  </div>
</template>

<style scoped>
.stacked-tags {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: nowrap;
  max-width: 100%;
}

.stacked-tag {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 99px;
  font-size: 11px;
  font-weight: 500;
  white-space: nowrap;
  border: 1px solid rgba(75, 114, 152, 0.45);
  background: #172334;
  color: #a9c2dc;
  box-shadow: -3px 0 8px rgba(10, 17, 27, 0.65);
  transition:
    margin 0.28s cubic-bezier(0.22, 1, 0.36, 1),
    transform 0.28s cubic-bezier(0.22, 1, 0.36, 1),
    border-color 0.2s ease,
    background-color 0.2s ease;
}

.stacked-tag + .stacked-tag {
  margin-left: -6px;
}

.stacked-tags:hover .stacked-tag + .stacked-tag,
.stacked-tags.is-expanded .stacked-tag + .stacked-tag {
  margin-left: 6px;
}

.stacked-tags:hover .stacked-tag,
.stacked-tags.is-expanded .stacked-tag {
  box-shadow: 0 2px 8px rgba(10, 17, 27, 0.35);
}

.tone-blue {
  background: rgba(31, 61, 90, 0.92);
  border-color: rgba(75, 163, 227, 0.42);
  color: #8ccbf5;
}

.tone-teal {
  background: rgba(24, 62, 62, 0.92);
  border-color: rgba(61, 165, 153, 0.45);
  color: #79d8c9;
}

.tone-ochre {
  background: rgba(68, 54, 28, 0.92);
  border-color: rgba(212, 162, 76, 0.45);
  color: #eac278;
}

.tone-coral {
  background: rgba(72, 34, 42, 0.92);
  border-color: rgba(217, 107, 118, 0.45);
  color: #f09aa3;
}

.tone-muted {
  background: rgba(26, 39, 56, 0.94);
  border-color: rgba(82, 110, 140, 0.4);
  color: #9bb4cd;
}
</style>
