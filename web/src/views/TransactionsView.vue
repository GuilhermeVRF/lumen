<script setup lang="ts">
import { Plus, Search } from '@lucide/vue'
import { refDebounced } from '@vueuse/core'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useCategories } from '@/api/categories'
import { useBankConnections } from '@/api/pluggy'
import {
  type Transaction,
  type TransactionFilters,
  useTransactions,
  useTransactionSummary,
} from '@/api/transactions'
import CategoryLabel from '@/components/lumen/CategoryLabel.vue'
import EmptyState from '@/components/lumen/EmptyState.vue'
import FilterChips from '@/components/lumen/FilterChips.vue'
import MoneyAmount from '@/components/lumen/MoneyAmount.vue'
import MonthSwitcher from '@/components/lumen/MonthSwitcher.vue'
import ManualTransactionDialog from '@/components/transactions/ManualTransactionDialog.vue'
import TransactionDetailSheet from '@/components/transactions/TransactionDetailSheet.vue'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { useMonth } from '@/composables/useMonth'
import PageHeader from '@/layout/PageHeader.vue'
import { formatCurrency, formatDateTime, formatShortDate } from '@/lib/format'

type Kind = 'all' | 'in' | 'out' | 'outside' | 'uncategorized'

const route = useRoute()
const router = useRouter()
const { month } = useMonth()
const { data: categories } = useCategories()
const { data: connections } = useBankConnections()

const search = ref('')
const debouncedSearch = refDebounced(search, 300)
const kind = ref<Kind>('all')
const accountId = ref('all')
const categoryId = ref('all')
const manualOpen = ref(false)

const kindOptions: { value: Kind; label: string }[] = [
  { value: 'all', label: 'Todas' },
  { value: 'in', label: 'Entradas' },
  { value: 'out', label: 'Saídas' },
  { value: 'outside', label: 'Fora dos totais' },
  { value: 'uncategorized', label: 'Sem categoria' },
]

const filters = computed<TransactionFilters>(() => ({
  month: month.value,
  q: debouncedSearch.value.trim() || undefined,
  direction: kind.value === 'in' || kind.value === 'out' ? kind.value : undefined,
  transfers:
    kind.value === 'outside'
      ? 'only'
      : kind.value === 'in' || kind.value === 'out'
        ? 'exclude'
        : 'include',
  uncategorized: kind.value === 'uncategorized' || undefined,
  account_id: accountId.value === 'all' ? undefined : Number(accountId.value),
  category_id: categoryId.value === 'all' ? undefined : Number(categoryId.value),
}))

const list = useTransactions(filters)
const { data: summary } = useTransactionSummary(filters)
const rows = computed(() => list.data.value?.pages.flatMap((page) => page.items) ?? [])
const accounts = computed(() => (connections.value ?? []).flatMap((item) => item.accounts))

const days = computed(() => {
  const groups = new Map<string, Transaction[]>()
  for (const row of rows.value) groups.set(row.date, [...(groups.get(row.date) ?? []), row])
  return [...groups.entries()]
})

const openId = computed(() => (route.query.open ? Number(route.query.open) : null))
const selected = computed(() => rows.value.find((row) => row.id === openId.value) ?? null)

function open(transaction: Transaction): void {
  void router.replace({ query: { ...route.query, open: String(transaction.id) } })
}

function close(): void {
  const query = { ...route.query }
  delete query.open
  void router.replace({ query })
}

function originLabel(transaction: Transaction): string {
  if (transaction.source === 'manual') return 'Lançamento manual'
  return transaction.account?.type === 'CREDIT' ? 'Cartão de crédito' : 'Conta'
}
</script>

<template>
  <PageHeader title="Transações">
    <template #title-extra>
      <MonthSwitcher />
    </template>
    <template #actions>
      <Button @click="manualOpen = true">
        <Plus />
        <span class="hidden sm:inline">Lançamento manual</span>
      </Button>
    </template>
  </PageHeader>

  <div class="flex flex-wrap items-center gap-3">
    <label class="relative max-w-sm min-w-60 flex-1">
      <span class="sr-only">Buscar</span>
      <Search class="text-subtle absolute top-3 left-3 size-4" aria-hidden="true" />
      <Input
        v-model="search"
        type="search"
        placeholder="Buscar descrição ou estabelecimento"
        class="pl-9"
      />
    </label>
    <FilterChips v-model="kind" :options="kindOptions" label="Tipo de transação" />
    <Select v-if="accounts.length" v-model="accountId">
      <SelectTrigger class="w-44" aria-label="Conta"><SelectValue /></SelectTrigger>
      <SelectContent>
        <SelectItem value="all">Todas as contas</SelectItem>
        <SelectItem v-for="account in accounts" :key="account.id" :value="String(account.id)">
          {{ account.name }}
        </SelectItem>
      </SelectContent>
    </Select>
    <Select v-model="categoryId">
      <SelectTrigger class="w-44" aria-label="Categoria"><SelectValue /></SelectTrigger>
      <SelectContent>
        <SelectItem value="all">Todas as categorias</SelectItem>
        <SelectItem v-for="category in categories" :key="category.id" :value="String(category.id)">
          {{ category.name }}
        </SelectItem>
      </SelectContent>
    </Select>
  </div>

  <p
    v-if="summary"
    class="text-muted-foreground tabular flex flex-wrap gap-x-6 gap-y-1 text-[13px]"
  >
    <span
      ><strong class="text-foreground">{{ summary.count }}</strong> transações</span
    >
    <span
      >Entradas
      <strong class="text-income">{{ formatCurrency(Number(summary.income)) }}</strong></span
    >
    <span
      >Saídas
      <strong class="text-expense">{{ formatCurrency(Number(summary.expense)) }}</strong></span
    >
    <span>{{ summary.outside_totals }} fora dos totais</span>
  </p>

  <section class="bg-card overflow-hidden rounded-lg border">
    <div v-if="list.isPending.value" class="flex flex-col gap-3 p-5">
      <Skeleton v-for="index in 6" :key="index" class="h-10" />
    </div>

    <EmptyState
      v-else-if="!rows.length"
      title="Nada por aqui"
      description="Nenhuma transação com esses filtros neste mês."
    >
      <template #icon><Search /></template>
    </EmptyState>

    <template v-else>
      <!-- Desktop: dense table -->
      <div class="hidden md:block">
        <div
          class="text-subtle grid grid-cols-[72px_minmax(0,1fr)_180px_150px_130px] gap-4 px-5 py-3 text-xs font-semibold"
        >
          <span>Data</span><span>Descrição</span><span>Categoria</span><span>Conta</span>
          <span class="text-right">Valor</span>
        </div>
        <button
          v-for="row in rows"
          :key="row.id"
          type="button"
          :class="[
            'grid min-h-14 w-full cursor-pointer grid-cols-[72px_minmax(0,1fr)_180px_150px_130px] items-center gap-4 border-t px-5 py-2 text-left text-sm',
            row.id === openId ? 'bg-accent' : 'hover:bg-muted',
          ]"
          @click="open(row)"
        >
          <span class="text-muted-foreground tabular">{{ formatShortDate(row.date) }}</span>
          <span class="flex min-w-0 flex-col gap-0.5">
            <span class="flex min-w-0 items-center gap-2">
              <span class="truncate font-medium">{{ row.description }}</span>
              <Badge v-if="row.status === 'pending'" variant="warning" class="h-5 text-[11px]"
                >pendente</Badge
              >
              <Badge v-if="row.is_transfer" class="h-5 text-[11px]">fora dos totais</Badge>
            </span>
            <span class="text-subtle truncate text-xs">{{
              row.merchant_name ?? originLabel(row)
            }}</span>
          </span>
          <CategoryLabel
            :name="row.category?.name"
            :color="row.category?.color"
            class="text-muted-foreground"
          />
          <span class="text-muted-foreground truncate">{{ row.account?.name ?? '—' }}</span>
          <MoneyAmount
            :amount="Number(row.amount)"
            :direction="row.direction"
            :muted="row.is_transfer"
            class="text-right font-semibold"
          />
        </button>
      </div>

      <!-- Mobile: list grouped by day -->
      <div class="md:hidden">
        <div v-for="[day, items] in days" :key="day" class="px-4">
          <div class="text-subtle pt-4 pb-1 text-xs font-semibold tracking-[0.04em] uppercase">
            {{ formatDateTime(day) }}
          </div>
          <button
            v-for="row in items"
            :key="row.id"
            type="button"
            class="flex min-h-14 w-full cursor-pointer items-center gap-3 py-2.5 text-left"
            @click="open(row)"
          >
            <span
              class="flex size-10 shrink-0 items-center justify-center rounded-xl text-xs font-bold text-white"
              :style="{ background: row.category?.color ?? '#A8A29E' }"
              aria-hidden="true"
            >
              {{ row.category ? row.description.slice(0, 2).toUpperCase() : '?' }}
            </span>
            <span class="flex min-w-0 flex-1 flex-col gap-0.5">
              <span class="truncate text-[15px] font-medium">{{ row.description }}</span>
              <span class="text-subtle truncate text-xs">
                {{ row.category?.name ?? 'Sem categoria' }} · {{ row.account?.name ?? 'Manual' }}
              </span>
            </span>
            <MoneyAmount
              :amount="Number(row.amount)"
              :direction="row.direction"
              :muted="row.is_transfer"
              class="text-[15px] font-semibold"
            />
          </button>
        </div>
      </div>

      <div v-if="list.hasNextPage.value" class="flex justify-center border-t p-4">
        <Button
          variant="outline"
          :disabled="list.isFetchingNextPage.value"
          @click="list.fetchNextPage()"
        >
          {{ list.isFetchingNextPage.value ? 'Carregando…' : 'Carregar mais' }}
        </Button>
      </div>
    </template>
  </section>

  <TransactionDetailSheet :transaction="selected" @close="close" />
  <ManualTransactionDialog v-model:open="manualOpen" />
</template>
