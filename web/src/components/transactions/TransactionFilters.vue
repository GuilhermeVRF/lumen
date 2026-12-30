<script setup lang="ts">
import { Search, SlidersHorizontal, X } from '@lucide/vue'
import { computed } from 'vue'

import type { Category } from '@/api/categories'
import type { Direction } from '@/api/transactions'
import FilterChips from '@/components/lumen/FilterChips.vue'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { EMPTY_FILTERS, type FilterState, panelFilterCount } from '@/lib/transactionFilters'

const props = defineProps<{
  accounts: { id: number; name: string }[]
  categories: Category[]
}>()
const state = defineModel<FilterState>({ required: true })
const search = defineModel<string>('search', { required: true })

const directionOptions: { value: Direction | 'all'; label: string }[] = [
  { value: 'all', label: 'Todas' },
  { value: 'in', label: 'Entradas' },
  { value: 'out', label: 'Saídas' },
]

const ALL = 'all'

function update(patch: Partial<FilterState>): void {
  state.value = { ...state.value, ...patch }
}

const direction = computed({
  get: () => state.value.direction,
  set: (value) => update({ direction: value }),
})
const accountId = computed({
  get: () => (state.value.accountId === null ? ALL : String(state.value.accountId)),
  set: (value: string) => update({ accountId: value === ALL ? null : Number(value) }),
})
const categoryId = computed({
  get: () => (state.value.categoryId === null ? ALL : String(state.value.categoryId)),
  set: (value: string) => update({ categoryId: value === ALL ? null : Number(value) }),
})

const activeCount = computed(() => panelFilterCount(state.value))

/** One removable tag per filter that is on inside the panel. */
const activeTags = computed(() => {
  const tags: { key: string; label: string; clear: Partial<FilterState> }[] = []
  const { accountId: account, categoryId: category } = state.value
  if (account !== null) {
    const name = props.accounts.find((item) => item.id === account)?.name ?? 'Conta'
    tags.push({ key: 'account', label: name, clear: { accountId: null } })
  }
  if (category !== null) {
    const name = props.categories.find((item) => item.id === category)?.name ?? 'Categoria'
    tags.push({ key: 'category', label: name, clear: { categoryId: null } })
  }
  if (state.value.uncategorized) {
    tags.push({ key: 'uncategorized', label: 'Sem categoria', clear: { uncategorized: false } })
  }
  if (state.value.outsideTotals) {
    tags.push({ key: 'outside', label: 'Fora dos totais', clear: { outsideTotals: false } })
  }
  return tags
})

function clearPanel(): void {
  update({ ...EMPTY_FILTERS, direction: state.value.direction })
}
</script>

<template>
  <div class="flex flex-col gap-3">
    <div class="flex flex-wrap items-center gap-3">
      <label class="relative min-w-60 flex-1">
        <span class="sr-only">Buscar</span>
        <Search class="text-subtle absolute top-3 left-3 size-4" aria-hidden="true" />
        <Input
          v-model="search"
          type="search"
          placeholder="Buscar descrição ou estabelecimento"
          class="pl-9"
        />
      </label>
      <FilterChips v-model="direction" :options="directionOptions" label="Tipo de transação" />
      <Popover>
        <PopoverTrigger as-child>
          <Button variant="outline">
            <SlidersHorizontal />
            Filtros
            <Badge v-if="activeCount" class="ml-0.5 h-5 min-w-5 px-1.5">{{ activeCount }}</Badge>
          </Button>
        </PopoverTrigger>
        <PopoverContent class="flex flex-col gap-4">
          <div v-if="accounts.length" class="flex flex-col gap-1.5">
            <Label for="filter-account">Conta</Label>
            <Select v-model="accountId">
              <SelectTrigger id="filter-account" class="w-full"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem :value="ALL">Todas as contas</SelectItem>
                <SelectItem
                  v-for="account in accounts"
                  :key="account.id"
                  :value="String(account.id)"
                >
                  {{ account.name }}
                </SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div class="flex flex-col gap-1.5">
            <Label for="filter-category">Categoria</Label>
            <Select v-model="categoryId">
              <SelectTrigger id="filter-category" class="w-full"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem :value="ALL">Todas as categorias</SelectItem>
                <SelectItem
                  v-for="category in categories"
                  :key="category.id"
                  :value="String(category.id)"
                >
                  {{ category.name }}
                </SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div class="flex items-center justify-between gap-3">
            <Label for="filter-uncategorized">Só sem categoria</Label>
            <Switch
              id="filter-uncategorized"
              :model-value="state.uncategorized"
              @update:model-value="update({ uncategorized: $event })"
            />
          </div>
          <div class="flex items-center justify-between gap-3">
            <Label for="filter-outside">Só fora dos totais</Label>
            <Switch
              id="filter-outside"
              :model-value="state.outsideTotals"
              @update:model-value="update({ outsideTotals: $event })"
            />
          </div>
        </PopoverContent>
      </Popover>
    </div>

    <div v-if="activeTags.length" class="flex flex-wrap items-center gap-2">
      <button
        v-for="tag in activeTags"
        :key="tag.key"
        type="button"
        class="bg-muted text-foreground hover:bg-muted/70 inline-flex h-7 cursor-pointer items-center gap-1 rounded-md px-2 text-xs font-medium"
        :aria-label="`Remover filtro ${tag.label}`"
        @click="update(tag.clear)"
      >
        {{ tag.label }}
        <X class="size-3.5" aria-hidden="true" />
      </button>
      <button
        type="button"
        class="text-muted-foreground hover:text-foreground cursor-pointer text-xs underline underline-offset-2"
        @click="clearPanel"
      >
        Limpar
      </button>
    </div>
  </div>
</template>
