<script setup lang="ts">
import { computed } from 'vue'

import CategoryLabel from '@/components/lumen/CategoryLabel.vue'
import { type BudgetTone, budgetTone } from '@/lib/budget'
import { formatCurrency } from '@/lib/format'

const props = defineProps<{
  name: string
  color: string
  spent: number
  limit: number
  monthProgress: number
}>()

const TONE_CLASS: Record<BudgetTone, string> = {
  ok: 'bg-income',
  ahead: 'bg-primary',
  over: 'bg-expense',
}

const tone = computed(() => budgetTone(props.spent, props.limit, props.monthProgress))
const width = computed(() => `${Math.min(props.spent / props.limit, 1) * 100}%`)
</script>

<template>
  <div class="flex flex-col gap-1.5">
    <div class="flex flex-wrap items-center justify-between gap-x-3 gap-y-0.5 text-sm">
      <CategoryLabel :name="name" :color="color" class="shrink-0 font-medium" />
      <span class="text-muted-foreground tabular">
        {{ formatCurrency(spent) }} de {{ formatCurrency(limit) }}
      </span>
    </div>
    <div
      class="bg-muted h-2 overflow-hidden rounded-full"
      role="meter"
      :aria-label="`Orçamento de ${name}`"
      :aria-valuenow="spent"
      :aria-valuemin="0"
      :aria-valuemax="limit"
    >
      <div :class="['h-full rounded-full', TONE_CLASS[tone]]" :style="{ width }" />
    </div>
  </div>
</template>
