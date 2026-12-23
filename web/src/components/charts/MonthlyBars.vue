<script setup lang="ts">
import { computed } from 'vue'

import { formatCurrency } from '@/lib/format'

const props = defineProps<{
  months: { label: string; income: number; expense: number; partial: boolean }[]
}>()

const max = computed(() =>
  Math.max(1, ...props.months.flatMap((month) => [month.income, month.expense])),
)

const height = (value: number) => `${(value / max.value) * 100}%`
</script>

<template>
  <div class="overflow-x-auto">
    <div class="flex min-w-[520px] flex-col gap-2">
      <div class="border-border flex h-56 items-end gap-3 border-b">
        <div
          v-for="month in months"
          :key="month.label"
          class="flex h-full flex-1 items-end justify-center gap-[3px]"
          :class="{ 'opacity-45': month.partial }"
        >
          <span
            class="bg-income max-w-[22px] flex-1 rounded-t"
            :style="{ height: height(month.income) }"
            :title="`Entradas: ${formatCurrency(month.income)}`"
          />
          <span
            class="bg-expense max-w-[22px] flex-1 rounded-t"
            :style="{ height: height(month.expense) }"
            :title="`Saídas: ${formatCurrency(month.expense)}`"
          />
        </div>
      </div>
      <div class="flex gap-3">
        <span
          v-for="month in months"
          :key="month.label"
          class="text-subtle flex-1 text-center text-xs"
        >
          {{ month.label }}
        </span>
      </div>
    </div>
  </div>
</template>
