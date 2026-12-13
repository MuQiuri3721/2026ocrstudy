<script setup lang="ts">
import { Toaster } from 'vue-sonner'
</script>

<template>
  <Toaster
    position="top-right"
    :duration="3200"
    rich-colors
    close-button
    :toast-options="{
      style: {
        fontFamily: 'var(--font-sans)',
        borderRadius: '10px'
      }
    }"
  />
  <router-view />
</template>
