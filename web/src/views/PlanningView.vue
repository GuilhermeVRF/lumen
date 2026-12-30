<script setup lang="ts">
import { CalendarDays, Plus, Trash2, Undo2 } from '@lucide/vue'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { toast } from 'vue-sonner'

import { useCategories } from '@/api/categories'
import {
  type Occurrence,
  type PlannedEntry,
  useBudgets,
  useDeleteBudget,
  usePlannedEntries,
  usePlanningMonth,
  useSaveBudget,
  useUnmarkPaid,
} from '@/api/planning'
import BudgetBar from '@/components/lumen/BudgetBar.vue'
import CategoryLabel from '@/components/lumen/CategoryLabel.vue'
import EmptyState from '@/components/lumen/EmptyState.vue'
import KpiCard from '@/components/lumen/KpiCard.vue'
import MoneyAmount from '@/components/lumen/MoneyAmount.vue'
import MonthSwitcher from '@/components/lumen/MonthSwitcher.vue'
import PlannedEntryDialog from '@/components/planning/PlannedEntryDialog.vue'
import PlannedStatusBadge from '@/components/planning/PlannedStatusBadge.vue'
import ReconcileDialog from '@/components/planning/ReconcileDialog.vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useMonth } from '@/composables/useMonth'
import PageHeader from '@/layout/PageHeader.vue'
import { formatCurrency, parseAmount } from '@/lib/format'
import { monthProgressOf } from '@/lib/month'
import { scheduleLabel } from '@/lib/recurrence'

type Tab = 'planned' | 'budgets'

const route = useRoute()
const router = useRouter()
const { month } = useMonth()

const tab = computed<Tab>({
  get: () => (route.query.tab === 'budgets' ? 'budgets' : 'planned'),
  set: (value) => void router.replace({ query: { ...route.query, tab: value } }),
})

const { data: planning, isPending } = usePlanningMonth(month)
const { data: entries } = usePlannedEntries()
const { data: budgets } = useBudgets(month)
const { data: categories } = useCategories()
const unmark = useUnmarkPaid()
const saveBudget = useSaveBudget()
const deleteBudget = useDeleteBudget()

const entryDialogOpen = ref(false)
const editingEntry = ref<PlannedEntry | null>(null)
const reconciling = ref<Occurrence | null>(null)
const newBudget = ref({ categoryId: '', limit: '' })

const entriesById = computed(() => new Map((entries.value ?? []).map((entry) => [entry.id, entry])))
const progress = computed(() => monthProgressOf(month.value))

const budgetSummary = computed(() => {
  const rows = budgets.value ?? []
  const spent = rows.reduce((sum, row) => sum + Number(row.spent), 0)
  const limit = rows.reduce((sum, row) => sum + Number(row.monthly_limit), 0)
  return { spent, limit, ratio: limit ? spent / limit : 0 }
})

const categoriesWithoutBudget = computed(() => {
  const taken = new Set((budgets.value ?? []).map((row) => row.category.id))
  return (categories.value ?? []).filter(
    (category) => category.kind === 'expense' && !taken.has(category.id),
  )
})

function openEntry(entry: PlannedEntry | null): void {
  editingEntry.value = entry
  entryDialogOpen.value = true
}

function label(occurrence: Occurrence): string {
  const entry = entriesById.value.get(occurrence.entry_id)
  if (!entry) return ''
  return scheduleLabel(
    { start: entry.start_date, frequency: entry.frequency, interval: entry.interval },
    { index: occurrence.index, total: occurrence.total },
  )
}

function undo(occurrence: Occurrence): void {
  unmark.mutate(
    { entryId: occurrence.entry_id, date: occurrence.date },
    {
      onSuccess: () => toast.success('Pagamento desfeito'),
      onError: (error) => toast.error(error.message),
    },
  )
}

function updateLimit(categoryId: number, text: string, current: string): void {
  const amount = parseAmount(text)
  if (amount === null || amount <= 0 || amount === Number(current)) return
  saveBudget.mutate(
    { categoryId, monthlyLimit: amount.toFixed(2) },
    {
      onSuccess: () => toast.success('Limite atualizado'),
      onError: (error) => toast.error(error.message),
    },
  )
}

function addBudget(): void {
  const amount = parseAmount(newBudget.value.limit)
  if (!newBudget.value.categoryId || amount === null || amount <= 0) {
    toast.error('Escolha a categoria e um limite maior que zero.')
    return
  }
  saveBudget.mutate(
    { categoryId: Number(newBudget.value.categoryId), monthlyLimit: amount.toFixed(2) },
    {
      onSuccess: () => {
        toast.success('Limite criado')
        newBudget.value = { categoryId: '', limit: '' }
      },
      onError: (error) => toast.error(error.message),
    },
  )
}

function removeBudget(categoryId: number): void {
  deleteBudget.mutate(categoryId, {
    onSuccess: () => toast.success('Limite removido'),
    onError: (error) => toast.error(error.message),
  })
}

function budgetNote(spent: number, limit: number, planned: number): string {
  if (spent > limit) return `Passou ${formatCurrency(spent - limit)} do limite`
  const parts = [`Sobram ${formatCurrency(limit - spent)}`]
  if (planned > 0) parts.push(`${formatCurrency(planned)} ainda previstos`)
  if (spent + planned > limit) parts.push('vai estourar')
  return parts.join(' · ')
}
</script>

<template>
  <PageHeader title="Planejamento">
    <template #title-extra>
      <MonthSwitcher allow-future />
    </template>
    <template #actions>
      <Button v-if="tab === 'planned'" @click="openEntry(null)">
        <Plus />
        <span class="hidden sm:inline">Nova conta planejada</span>
      </Button>
    </template>
  </PageHeader>

  <Tabs v-model="tab">
    <TabsList variant="line" class="w-full justify-start border-b">
      <TabsTrigger value="planned" class="flex-none px-4">Contas planejadas</TabsTrigger>
      <TabsTrigger value="budgets" class="flex-none px-4">Orçamento por categoria</TabsTrigger>
    </TabsList>

    <TabsContent value="planned" class="flex flex-col gap-5 pt-5">
      <div v-if="isPending" class="flex flex-col gap-3">
        <Skeleton v-for="index in 5" :key="index" class="h-14 rounded-lg" />
      </div>

      <template v-else-if="planning">
        <div class="grid grid-cols-[repeat(auto-fit,minmax(200px,1fr))] gap-4">
          <KpiCard label="Saídas planejadas">
            <MoneyAmount :amount="Number(planning.totals.planned_expense)" />
          </KpiCard>
          <KpiCard label="Já pagas">
            <MoneyAmount :amount="Number(planning.totals.settled_expense)" class="text-income" />
            <template #hint>pagas ou com pagamento sugerido</template>
          </KpiCard>
          <KpiCard label="Ainda a pagar">
            <MoneyAmount :amount="Number(planning.totals.open_expense)" />
          </KpiCard>
        </div>

        <section class="bg-card overflow-hidden rounded-lg border">
          <EmptyState
            v-if="!planning.occurrences.length"
            title="Nenhuma conta planejada neste mês"
            description="Cadastre aluguel, assinaturas, parcelas e salário para acompanhar o que vence e prever o fim do mês."
          >
            <template #icon><CalendarDays /></template>
            <Button size="sm" @click="openEntry(null)">Nova conta planejada</Button>
          </EmptyState>

          <template v-else>
            <div
              class="text-subtle hidden grid-cols-[56px_minmax(0,1fr)_170px_110px_130px_140px] gap-4 px-5 py-3 text-xs font-semibold md:grid"
            >
              <span>Dia</span><span>Conta</span><span>Categoria</span><span>Status</span>
              <span class="text-right">Valor</span><span />
            </div>
            <div
              v-for="occurrence in planning.occurrences"
              :key="`${occurrence.entry_id}-${occurrence.date}`"
              class="grid grid-cols-[44px_minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1 border-t px-5 py-3 text-sm md:grid-cols-[56px_minmax(0,1fr)_170px_110px_130px_140px]"
            >
              <span class="tabular text-base font-bold">{{ occurrence.date.slice(8, 10) }}</span>
              <button
                type="button"
                class="flex min-w-0 cursor-pointer flex-col gap-0.5 text-left"
                @click="openEntry(entriesById.get(occurrence.entry_id) ?? null)"
              >
                <span class="truncate font-medium hover:underline">{{ occurrence.name }}</span>
                <span class="text-subtle truncate text-xs">{{ label(occurrence) }}</span>
              </button>
              <CategoryLabel
                :name="occurrence.category?.name"
                :color="occurrence.category?.color"
                class="text-muted-foreground hidden md:inline-flex"
              />
              <span class="hidden md:block">
                <PlannedStatusBadge :status="occurrence.status" />
              </span>
              <MoneyAmount
                :amount="Number(occurrence.amount)"
                :direction="occurrence.direction === 'in' ? 'in' : undefined"
                class="text-right font-semibold"
              />
              <span
                class="col-span-3 flex items-center justify-between gap-2 md:col-span-1 md:justify-end"
              >
                <span class="md:hidden"><PlannedStatusBadge :status="occurrence.status" /></span>
                <Button
                  v-if="occurrence.status !== 'paid'"
                  variant="outline"
                  size="sm"
                  @click="reconciling = occurrence"
                >
                  {{ occurrence.status === 'suggested' ? 'Confirmar' : 'Conciliar' }}
                </Button>
                <span v-else class="flex items-center gap-1">
                  <span class="text-subtle max-w-28 truncate text-xs">
                    {{ occurrence.payment?.transaction?.description ?? 'pago à mão' }}
                  </span>
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    aria-label="Desfazer pagamento"
                    @click="undo(occurrence)"
                  >
                    <Undo2 />
                  </Button>
                </span>
              </span>
            </div>
          </template>
        </section>
        <p class="text-subtle text-[13px]">
          O Lumen sugere o pagamento quando chega uma transação com valor até 5% diferente, até 5
          dias da data e mesma categoria. Quando só uma transação combina com a conta, ele marca
          como paga sozinho.
        </p>
      </template>
    </TabsContent>

    <TabsContent value="budgets" class="flex flex-col gap-5 pt-5">
      <section
        v-if="budgets?.length"
        class="bg-card flex flex-wrap items-center gap-6 rounded-lg border p-5"
      >
        <div class="flex flex-[1_1_240px] flex-col gap-1.5">
          <span class="text-muted-foreground text-[13px]">Gasto nas categorias com limite</span>
          <span class="font-heading tabular text-[26px] font-semibold">
            {{ formatCurrency(budgetSummary.spent) }}
            <span class="text-subtle text-base font-medium">
              de {{ formatCurrency(budgetSummary.limit) }}
            </span>
          </span>
        </div>
        <div class="flex flex-[2_1_320px] flex-col gap-2">
          <div class="bg-muted h-2.5 overflow-hidden rounded-full">
            <div
              :class="[
                'h-full rounded-full',
                budgetSummary.ratio > 1
                  ? 'bg-expense'
                  : budgetSummary.ratio > progress + 0.2
                    ? 'bg-primary'
                    : 'bg-income',
              ]"
              :style="{ width: `${Math.min(budgetSummary.ratio, 1) * 100}%` }"
            />
          </div>
          <span class="text-subtle text-[13px]">
            {{ Math.round(budgetSummary.ratio * 100) }}% usado com {{ Math.round(progress * 100) }}%
            do mês corrido.
          </span>
        </div>
      </section>

      <section class="bg-card rounded-lg border">
        <div
          v-for="budget in budgets"
          :key="budget.category.id"
          class="flex flex-wrap items-center gap-x-5 gap-y-2 border-b px-5 py-4"
        >
          <div class="flex min-w-0 flex-[1_1_320px] flex-col gap-1">
            <BudgetBar
              :name="budget.category.name"
              :color="budget.category.color"
              :spent="Number(budget.spent)"
              :limit="Number(budget.monthly_limit)"
              :month-progress="progress"
            />
            <span class="text-subtle text-xs">
              {{
                budgetNote(
                  Number(budget.spent),
                  Number(budget.monthly_limit),
                  Number(budget.planned_remaining),
                )
              }}
            </span>
          </div>
          <label class="text-subtle flex items-center gap-2 text-[13px]">
            limite
            <Input
              :model-value="Number(budget.monthly_limit).toFixed(2).replace('.', ',')"
              inputmode="decimal"
              class="tabular h-9 w-28 text-right"
              :aria-label="`Limite de ${budget.category.name}`"
              @change="
                (event: Event) =>
                  updateLimit(
                    budget.category.id,
                    (event.target as HTMLInputElement).value,
                    budget.monthly_limit,
                  )
              "
            />
          </label>
          <Button
            variant="ghost"
            size="icon-sm"
            :aria-label="`Remover limite de ${budget.category.name}`"
            @click="removeBudget(budget.category.id)"
          >
            <Trash2 />
          </Button>
        </div>

        <form
          v-if="categoriesWithoutBudget.length"
          class="flex flex-wrap items-end gap-3 px-5 py-4"
          @submit.prevent="addBudget"
        >
          <div class="flex min-w-48 flex-1 flex-col gap-1.5">
            <Label>Nova categoria com limite</Label>
            <Select v-model="newBudget.categoryId">
              <SelectTrigger class="w-full"
                ><SelectValue placeholder="Escolha a categoria"
              /></SelectTrigger>
              <SelectContent>
                <SelectItem
                  v-for="category in categoriesWithoutBudget"
                  :key="category.id"
                  :value="String(category.id)"
                >
                  {{ category.name }}
                </SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div class="flex w-36 flex-col gap-1.5">
            <Label for="new-budget-limit">Limite mensal (R$)</Label>
            <Input
              id="new-budget-limit"
              v-model="newBudget.limit"
              inputmode="decimal"
              placeholder="0,00"
              class="tabular"
            />
          </div>
          <Button type="submit" variant="outline" :disabled="saveBudget.isPending.value">
            Adicionar
          </Button>
        </form>
      </section>
    </TabsContent>
  </Tabs>

  <PlannedEntryDialog v-model:open="entryDialogOpen" :entry="editingEntry" />
  <ReconcileDialog :occurrence="reconciling" @close="reconciling = null" />
</template>
