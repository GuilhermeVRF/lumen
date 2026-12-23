<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    segments: { name: string; color: string; value: number }[]
    size?: number
    label?: string
  }>(),
  { size: 150, label: '' },
)

// Circumference 100 makes dash lengths read as percentages.
const RADIUS = 15.915

const arcs = computed(() => {
  const total = props.segments.reduce((sum, segment) => sum + segment.value, 0) || 1
  let consumed = 0
  return props.segments.map((segment) => {
    const share = (segment.value / total) * 100
    const arc = {
      ...segment,
      dash: `${share} ${100 - share}`,
      // Start at 12 o'clock and go clockwise.
      offset: String(25 - consumed),
      share,
    }
    consumed += share
    return arc
  })
})

const description = computed(() =>
  arcs.value.map((arc) => `${arc.name} ${Math.round(arc.share)}%`).join(', '),
)
</script>

<template>
  <div class="relative shrink-0" :style="{ width: `${size}px`, height: `${size}px` }">
    <svg :width="size" :height="size" viewBox="0 0 42 42" role="img" :aria-label="description">
      <circle cx="21" cy="21" :r="RADIUS" fill="none" class="stroke-muted" stroke-width="5" />
      <circle
        v-for="arc in arcs"
        :key="arc.name"
        cx="21"
        cy="21"
        :r="RADIUS"
        fill="none"
        :stroke="arc.color"
        stroke-width="5"
        :stroke-dasharray="arc.dash"
        :stroke-dashoffset="arc.offset"
      />
    </svg>
    <div
      v-if="label || $slots.default"
      class="absolute inset-0 flex flex-col items-center justify-center"
    >
      <slot>
        <span class="text-subtle text-[11px]">total</span>
        <span class="tabular text-[15px] font-bold">{{ label }}</span>
      </slot>
    </div>
  </div>
</template>
