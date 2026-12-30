<script setup lang="ts">
import { Toaster } from 'vue-sonner'
import { useViewport } from '@/composables/useViewport'

const { isMobile } = useViewport()
</script>

<template>
  <Toaster
    theme="dark"
    :position="isMobile ? 'top-center' : 'top-right'"
    :duration="2600"
    :offset="isMobile ? 58 : 14"
    rich-colors
    :toast-options="{
      style: {
        fontFamily: 'var(--font-sans)',
        borderRadius: '8px',
        background: '#1D2C3D',
        border: '1px solid #314863',
        color: '#EAF3FC'
      }
    }"
  />
  <router-view />
</template>
