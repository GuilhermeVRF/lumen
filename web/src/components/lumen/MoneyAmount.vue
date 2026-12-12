<script setup lang="ts">
import { computed, type HTMLAttributes } from 'vue'

import { type Direction, formatCurrency, formatSignedCurrency } from '@/lib/format'
import { cn } from '@/lib/utils'

const props = withDefaults(
  defineProps<{
    amount: number
    /** Omit for a plain balance; set to colour and sign income/expense. */
    direction?: Direction
    /** Transfers and other amounts kept out of totals are shown muted. */
    muted?: boolean
    class?: HTMLAttributes['class']
  }>(),
  { direction: undefined, muted: false, class: undefined },
)

const text = computed(() =>
  props.direction
    ? formatSignedCurrency(props.amount, props.direction)
    : formatCurrency(props.amount),
)

const tone = computed(() => {
  if (props.muted) return 'text-subtle'
  if (props.direction === 'in') return 'text-income'
  if (props.direction === 'out') return 'text-expense'
  return ''
})
</script>

<template>
  <span :class="cn('tabular whitespace-nowrap', tone, props.class)">{{ text }}</span>
</template>
