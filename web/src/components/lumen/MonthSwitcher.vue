<script setup lang="ts">
import { ChevronLeft, ChevronRight } from '@lucide/vue'

import { Button } from '@/components/ui/button'
import { useMonth } from '@/composables/useMonth'

withDefaults(defineProps<{ allowFuture?: boolean }>(), { allowFuture: false })

const { label, isCurrent, previous, next } = useMonth()
</script>

<template>
  <div class="bg-card flex items-center rounded-[10px] border">
    <Button variant="ghost" size="icon" aria-label="Mês anterior" @click="previous">
      <ChevronLeft />
    </Button>
    <span class="min-w-32 px-1 text-center text-sm font-semibold" aria-live="polite">
      {{ label }}
    </span>
    <Button
      variant="ghost"
      size="icon"
      aria-label="Próximo mês"
      :disabled="isCurrent && !allowFuture"
      @click="next"
    >
      <ChevronRight />
    </Button>
  </div>
</template>
