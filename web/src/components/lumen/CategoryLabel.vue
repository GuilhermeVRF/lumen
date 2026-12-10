<script setup lang="ts">
import { UNCATEGORIZED_COLOR } from '@/lib/categories'

withDefaults(defineProps<{ name?: string | null; color?: string | null; chip?: boolean }>(), {
  name: null,
  color: null,
  chip: false,
})
</script>

<template>
  <span
    :class="[
      'inline-flex min-w-0 items-center gap-2',
      chip && 'bg-card h-8 rounded-full border px-3 text-[13px] font-medium',
      chip && !name && 'border-dashed',
    ]"
  >
    <span
      class="size-2 shrink-0 rounded-full"
      :style="{ background: color ?? UNCATEGORIZED_COLOR }"
      aria-hidden="true"
    />
    <span class="truncate">{{ name ?? 'Sem categoria' }}</span>
  </span>
</template>
