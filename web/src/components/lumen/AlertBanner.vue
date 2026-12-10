<script setup lang="ts">
import { TriangleAlert } from '@lucide/vue'

withDefaults(defineProps<{ tone?: 'warning' | 'error' }>(), { tone: 'warning' })
</script>

<template>
  <div
    role="alert"
    :class="[
      'flex flex-wrap items-center gap-3 rounded-lg px-4 py-3 text-sm leading-snug',
      tone === 'warning' ? 'bg-warning-soft text-warning-ink' : 'bg-expense-soft text-expense-ink',
    ]"
  >
    <TriangleAlert class="size-[18px] shrink-0" aria-hidden="true" />
    <span class="min-w-0 flex-1"><slot /></span>
    <slot name="actions" />
  </div>
</template>
