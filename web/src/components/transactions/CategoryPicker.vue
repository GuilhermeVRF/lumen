<script setup lang="ts">
import { computed } from 'vue'

import type { Category } from '@/api/categories'

const props = defineProps<{ categories: Category[]; selectedId: number | null }>()
const emit = defineEmits<{ pick: [categoryId: number | null] }>()

const ordered = computed(() =>
  [...props.categories].sort(
    (a, b) => a.kind.localeCompare(b.kind) || a.name.localeCompare(b.name),
  ),
)
</script>

<template>
  <div class="grid grid-cols-2 gap-2" role="radiogroup" aria-label="Categoria">
    <button
      v-for="category in ordered"
      :key="category.id"
      type="button"
      role="radio"
      :aria-checked="category.id === selectedId"
      :class="[
        'bg-card flex h-9 cursor-pointer items-center gap-2 rounded-lg border px-2.5 text-left text-[13px] transition-colors',
        category.id === selectedId ? 'border-primary bg-accent font-semibold' : 'hover:bg-muted',
      ]"
      @click="emit('pick', category.id)"
    >
      <span class="size-2 shrink-0 rounded-full" :style="{ background: category.color }" />
      <span class="truncate">{{ category.name }}</span>
    </button>
    <button
      type="button"
      role="radio"
      :aria-checked="selectedId === null"
      :class="[
        'flex h-9 cursor-pointer items-center gap-2 rounded-lg border border-dashed px-2.5 text-left text-[13px]',
        selectedId === null ? 'border-primary bg-accent font-semibold' : 'hover:bg-muted',
      ]"
      @click="emit('pick', null)"
    >
      <span class="size-2 shrink-0 rounded-full bg-[#A8A29E]" />
      Sem categoria
    </button>
  </div>
</template>
