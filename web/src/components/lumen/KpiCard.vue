<script setup lang="ts">
defineProps<{ label: string }>()
</script>

<template>
  <div class="bg-card flex flex-col gap-2 rounded-lg border p-5">
    <span class="text-muted-foreground text-[13px]">{{ label }}</span>
    <span class="font-heading text-[28px] leading-tight font-semibold tracking-[-0.02em]">
      <slot />
    </span>
    <span
      v-if="$slots.hint"
      class="text-subtle flex flex-wrap items-center gap-x-1.5 gap-y-1 text-[13px]"
    >
      <slot name="hint" />
    </span>
  </div>
</template>
