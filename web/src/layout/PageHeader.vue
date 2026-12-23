<script setup lang="ts">
import ThemeToggle from '@/layout/ThemeToggle.vue'

defineProps<{ title: string; subtitle?: string }>()
</script>

<template>
  <header class="flex flex-wrap items-center justify-between gap-4">
    <div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <h1 class="font-heading text-[26px] font-bold tracking-[-0.02em] md:text-[28px]">
        {{ title }}
      </h1>
      <span v-if="subtitle" class="text-subtle text-sm">{{ subtitle }}</span>
      <slot name="title-extra" />
    </div>
    <div class="flex items-center gap-2">
      <slot name="actions" />
      <ThemeToggle />
    </div>
  </header>
</template>
