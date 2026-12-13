<script setup lang="ts">
import { Toaster } from 'vue-sonner'
import { useCardSpotlight } from '@/composables/useMotion'

useCardSpotlight()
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
  <router-view v-slot="{ Component, route }">
    <transition name="page" mode="out-in">
      <component :is="Component" :key="route.path" />
    </transition>
  </router-view>
</template>
