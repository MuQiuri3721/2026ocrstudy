<script setup lang="ts">
import { Toaster } from 'vue-sonner'
</script>

<template>
  <Toaster
    theme="dark"
    position="top-right"
    :duration="3200"
    rich-colors
    close-button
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
