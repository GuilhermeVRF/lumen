<script setup lang="ts">
import { computed } from 'vue'

import type { ChartPoint } from '@/lib/forecast'
import { formatCompact, formatSignedCurrency } from '@/lib/format'

const props = defineProps<{
  actual: ChartPoint[]
  forecast: ChartPoint[]
  lastDay: number
  /** Day of "today" inside the month, or null for months that are not running. */
  today: number | null
}>()

const WIDTH = 620
const HEIGHT = 190
const LEFT = 44
const TOP = 16

const bounds = computed(() => {
  const values = [0, ...[...props.actual, ...props.forecast].map((point) => point.value)]
  const max = Math.max(...values)
  const min = Math.min(...values)
  const padding = (max - min || 1) * 0.12
  return { max: max + padding, min: min - padding }
})

function x(day: number): number {
  return LEFT + ((day - 1) / Math.max(props.lastDay - 1, 1)) * (WIDTH - LEFT - 8)
}

function y(value: number): number {
  const { max, min } = bounds.value
  return TOP + ((max - value) / (max - min)) * (HEIGHT - TOP - 20)
}

const path = (points: ChartPoint[]) =>
  points.map((point) => `${x(point.day).toFixed(1)},${y(point.value).toFixed(1)}`).join(' ')

const area = computed(() => {
  if (!props.actual.length) return ''
  const zero = y(0).toFixed(1)
  const first = x(props.actual[0]!.day).toFixed(1)
  const last = x(props.actual.at(-1)!.day).toFixed(1)
  return `${first},${zero} ${path(props.actual)} ${last},${zero}`
})

const yTicks = computed(() => {
  const { max, min } = bounds.value
  const ticks = [0]
  if (max > 0) ticks.push(Math.round(max * 0.8))
  if (min < 0) ticks.push(Math.round(min * 0.8))
  return ticks
})

const xTicks = computed(() => [1, 8, 15, 22, props.lastDay])
const todayPoint = computed(() => (props.today ? props.actual.at(-1) : undefined))

const description = computed(() => {
  const last = props.actual.at(-1)
  const end = props.forecast.at(-1)
  if (!last) return 'Sem movimentações no mês.'
  const parts = [
    `Resultado acumulado: ${formatSignedCurrency(Math.abs(last.value), last.value >= 0 ? 'in' : 'out')}`,
  ]
  if (end)
    parts.push(
      `previsão no fim do mês ${formatSignedCurrency(Math.abs(end.value), end.value >= 0 ? 'in' : 'out')}`,
    )
  return parts.join(', ')
})
</script>

<template>
  <svg
    :viewBox="`0 0 ${WIDTH} ${HEIGHT + 8}`"
    class="h-auto w-full"
    role="img"
    :aria-label="description"
  >
    <g class="fill-subtle text-[10px]">
      <text v-for="tick in yTicks" :key="tick" x="0" :y="y(tick) + 3">
        {{ formatCompact(tick) }}
      </text>
      <text v-for="day in xTicks" :key="day" :x="x(day)" :y="HEIGHT + 6" text-anchor="middle">
        {{ day }}
      </text>
    </g>
    <line
      v-for="tick in yTicks"
      :key="`grid-${tick}`"
      :x1="LEFT"
      :x2="WIDTH"
      :y1="y(tick)"
      :y2="y(tick)"
      :class="tick === 0 ? 'stroke-border-strong' : 'stroke-border'"
      stroke-width="1"
    />
    <polygon v-if="area" :points="area" class="fill-primary/15" />
    <polyline
      v-if="actual.length"
      :points="path(actual)"
      fill="none"
      class="stroke-primary"
      stroke-width="3"
      stroke-linejoin="round"
      stroke-linecap="round"
    />
    <polyline
      v-if="forecast.length"
      :points="path(forecast)"
      fill="none"
      class="stroke-subtle"
      stroke-width="2"
      stroke-dasharray="5 5"
    />
    <template v-if="todayPoint">
      <line
        :x1="x(todayPoint.day)"
        :x2="x(todayPoint.day)"
        :y1="TOP - 6"
        :y2="HEIGHT - 4"
        class="stroke-muted-foreground"
        stroke-width="1"
        stroke-dasharray="2 3"
      />
      <circle
        :cx="x(todayPoint.day)"
        :cy="y(todayPoint.value)"
        r="5"
        class="fill-primary stroke-card"
        stroke-width="2"
      />
    </template>
  </svg>
</template>
