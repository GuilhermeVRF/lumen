<script setup lang="ts">
defineProps<{ title: string; description?: string }>()
</script>

<template>
  <div class="flex flex-col items-center justify-center gap-3 px-6 py-12 text-center">
    <span
      v-if="$slots.icon"
      class="bg-accent text-primary-text flex size-12 items-center justify-center rounded-[14px] [&_svg]:size-[22px]"
    >
      <slot name="icon" />
    </span>
    <span class="text-base font-semibold">{{ title }}</span>
    <span v-if="description" class="text-muted-foreground max-w-xs text-sm leading-relaxed">
      {{ description }}
    </span>
    <div v-if="$slots.default" class="pt-1">
      <slot />
    </div>
  </div>
</template>
