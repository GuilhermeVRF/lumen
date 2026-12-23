<script setup lang="ts">
import { Landmark, RefreshCw, ShieldCheck } from '@lucide/vue'
import { computed, ref } from 'vue'
import { toast } from 'vue-sonner'

import { useDashboard } from '@/api/dashboard'
import { needsReconnect, useBankConnections, useSyncConnection } from '@/api/pluggy'
import { useBudgets } from '@/api/planning'
import { useRecentTransactions } from '@/api/transactions'
import CumulativeChart from '@/components/charts/CumulativeChart.vue'
import DonutChart from '@/components/charts/DonutChart.vue'
import AlertBanner from '@/components/lumen/AlertBanner.vue'
import BudgetBar from '@/components/lumen/BudgetBar.vue'
import CategoryLabel from '@/components/lumen/CategoryLabel.vue'
import KpiCard from '@/components/lumen/KpiCard.vue'
import MoneyAmount from '@/components/lumen/MoneyAmount.vue'
import MonthSwitcher from '@/components/lumen/MonthSwitcher.vue'
import ConnectBankButton from '@/components/pluggy/ConnectBankButton.vue'
import PlannedStatusBadge from '@/components/planning/PlannedStatusBadge.vue'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { useMonth } from '@/composables/useMonth'
import PageHeader from '@/layout/PageHeader.vue'
import { forecastLine } from '@/lib/forecast'
import { formatCurrency, formatDateTime, formatShortDate, formatVariation } from '@/lib/format'
import { monthProgressOf } from '@/lib/month'

const { month } = useMonth()
const { data: dashboard, isPending } = useDashboard(month)
const { data: budgets } = useBudgets(month)
const { data: connections } = useBankConnections()
const { data: recent } = useRecentTransactions(5)
const sync = useSyncConnection()
const syncing = ref(false)

const broken = computed(() => (connections.value ?? []).filter(needsReconnect))
const isEmpty = computed(
  () =>
    !connections.value?.length &&
    dashboard.value &&
    !dashboard.value.daily.some((day) => Number(day.income) || Number(day.expense)),
)
const lastSync = computed(() => {
  const stamps = (connections.value ?? [])
    .map((connection) => connection.last_synced_at)
    .filter((stamp): stamp is string => Boolean(stamp))
    .sort()
  return stamps.at(-1)
})

const chart = computed(() => {
  const data = dashboard.value
  if (!data) return null
  const lastDay = Number(data.period.end.slice(8, 10))
  const actual = data.daily.map((day) => ({
    day: Number(day.date.slice(8, 10)),
    value: Number(day.cumulative_result),
  }))
  const runningMonth = data.daily.length > 0 && data.daily.length < lastDay
  const today = runningMonth ? actual.at(-1)!.day : null
  const forecast = today
    ? forecastLine(
        actual.at(-1)!.value,
        today,
        lastDay,
        data.planned
          .filter((item) => item.status === 'open' || item.status === 'late')
          .map((item) => ({
            day: Number(item.date.slice(8, 10)),
            amount: item.direction === 'in' ? Number(item.amount) : -Number(item.amount),
          })),
      )
    : []
  return { actual, forecast, lastDay, today }
})

const donutTotal = computed(() =>
  (dashboard.value?.spending_by_category ?? []).reduce((sum, item) => sum + Number(item.amount), 0),
)

function variation(ratio: number | null, kind: 'income' | 'expense') {
  if (ratio === null) return null
  const up = ratio > 0
  // More income is good; more spending is bad.
  const good = kind === 'income' ? up : !up
  return { text: `${up ? '▲' : '▼'} ${formatVariation(Math.abs(ratio))}`, good }
}

const comparisonLabel = computed(() => {
  const previous = dashboard.value?.comparison.previous
  if (!previous) return ''
  return `vs. ${formatShortDate(previous.start)}–${formatShortDate(previous.end)}`
})

async function syncAll(): Promise<void> {
  syncing.value = true
  try {
    for (const connection of (connections.value ?? []).filter((item) => !needsReconnect(item))) {
      await sync.mutateAsync(connection.id)
    }
    toast.success('Tudo atualizado')
  } catch (error) {
    toast.error(error instanceof Error ? error.message : 'Falha ao sincronizar')
  } finally {
    syncing.value = false
  }
}
</script>

<template>
  <PageHeader title="Visão geral">
    <template #title-extra>
      <MonthSwitcher />
    </template>
    <template v-if="connections?.length" #actions>
      <span v-if="lastSync" class="text-subtle hidden text-[13px] lg:inline">
        Atualizado em {{ formatDateTime(lastSync) }}
      </span>
      <Button variant="outline" :disabled="syncing" @click="syncAll">
        <RefreshCw :class="{ 'animate-spin': syncing }" />
        {{ syncing ? 'Sincronizando…' : 'Sincronizar' }}
      </Button>
    </template>
  </PageHeader>

  <AlertBanner v-for="connection in broken" :key="connection.id">
    <strong>{{ connection.connector_name }} precisa de nova autorização.</strong>
    Até lá os saldos e transações dele podem estar defasados.
    <template #actions>
      <RouterLink :to="{ name: 'accounts' }">
        <Button size="sm" variant="outline">Reconectar</Button>
      </RouterLink>
    </template>
  </AlertBanner>

  <div v-if="isPending" class="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
    <Skeleton v-for="index in 4" :key="index" class="h-32 rounded-lg" />
  </div>

  <section
    v-else-if="isEmpty"
    class="bg-card flex flex-wrap items-center gap-10 rounded-lg border p-6 md:p-10"
  >
    <div class="flex min-w-0 flex-[1_1_380px] flex-col gap-4">
      <span class="text-primary-text text-[13px] font-semibold tracking-[0.06em] uppercase">
        Primeiros passos
      </span>
      <h2 class="font-heading text-[30px] leading-tight font-bold tracking-[-0.03em]">
        Vamos acender a luz nas suas finanças
      </h2>
      <p class="text-muted-foreground max-w-xl leading-relaxed">
        Conecte seus bancos pelo Open Finance. O Lumen traz até 12 meses de histórico, categoriza
        tudo e mantém atualizado sozinho.
      </p>
      <div class="flex flex-wrap gap-3 pt-2">
        <ConnectBankButton>Conectar meu primeiro banco</ConnectBankButton>
        <RouterLink :to="{ name: 'transactions' }">
          <Button variant="outline">Lançar algo manualmente</Button>
        </RouterLink>
      </div>
    </div>
    <ul class="flex min-w-0 flex-[1_1_320px] flex-col gap-3">
      <li
        v-for="(step, index) in [
          ['Conecte um banco', 'Autorize no app do banco e volte. Leva uns 2 minutos.'],
          ['Revise as categorias', 'Corrija uma vez e crie regras para as próximas.'],
          ['Planeje o mês', 'Cadastre contas fixas e limites por categoria.'],
        ]"
        :key="step[0]"
        class="bg-background flex gap-4 rounded-lg border p-4"
      >
        <span
          class="bg-accent text-primary-text flex size-8 shrink-0 items-center justify-center rounded-full text-sm font-bold"
        >
          {{ index + 1 }}
        </span>
        <span class="flex flex-col gap-1">
          <span class="font-semibold">{{ step[0] }}</span>
          <span class="text-muted-foreground text-sm">{{ step[1] }}</span>
        </span>
      </li>
    </ul>
  </section>

  <template v-else-if="dashboard">
    <div class="grid grid-cols-[repeat(auto-fit,minmax(220px,1fr))] gap-4">
      <KpiCard label="Saldo em contas">
        <MoneyAmount :amount="Number(dashboard.balances.accounts)" />
        <template #hint>
          Fatura aberta: <MoneyAmount :amount="Number(dashboard.balances.credit_cards_open)" />
        </template>
      </KpiCard>
      <KpiCard label="Entradas">
        <MoneyAmount :amount="Number(dashboard.totals.income)" class="text-income" />
        <template v-if="variation(dashboard.comparison.income_variation, 'income')" #hint>
          <Badge
            :variant="
              variation(dashboard.comparison.income_variation, 'income')!.good
                ? 'income'
                : 'expense'
            "
            class="tabular"
          >
            {{ variation(dashboard.comparison.income_variation, 'income')!.text }}
          </Badge>
          {{ comparisonLabel }}
        </template>
      </KpiCard>
      <KpiCard label="Saídas">
        <MoneyAmount :amount="Number(dashboard.totals.expense)" class="text-expense" />
        <template v-if="variation(dashboard.comparison.expense_variation, 'expense')" #hint>
          <Badge
            :variant="
              variation(dashboard.comparison.expense_variation, 'expense')!.good
                ? 'income'
                : 'expense'
            "
            class="tabular"
          >
            {{ variation(dashboard.comparison.expense_variation, 'expense')!.text }}
          </Badge>
          {{ comparisonLabel }}
        </template>
      </KpiCard>
      <KpiCard label="Resultado do mês">
        <MoneyAmount
          :amount="Math.abs(Number(dashboard.result))"
          :direction="Number(dashboard.result) >= 0 ? 'in' : 'out'"
          class="text-foreground"
        />
        <template v-if="chart?.today" #hint>
          Previsão no fim do mês:
          <MoneyAmount
            :amount="Math.abs(Number(dashboard.forecast_result))"
            :direction="Number(dashboard.forecast_result) >= 0 ? 'in' : 'out'"
            class="text-foreground font-semibold"
          />
        </template>
      </KpiCard>
    </div>

    <div class="grid gap-4 xl:grid-cols-3">
      <section class="bg-card flex flex-col gap-4 rounded-lg border p-6 xl:col-span-2">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex flex-col gap-1">
            <h2 class="text-base font-semibold">Resultado acumulado</h2>
            <span class="text-subtle text-[13px]">
              Entradas menos saídas, dia a dia.
              <template v-if="chart?.today">Tracejado: previsão com os planejados.</template>
            </span>
          </div>
          <div class="text-muted-foreground flex gap-3.5 text-xs">
            <span class="flex items-center gap-1.5">
              <span class="bg-primary h-[3px] w-3.5 rounded" aria-hidden="true" />Realizado
            </span>
            <span v-if="chart?.today" class="flex items-center gap-1.5">
              <span class="border-subtle w-3.5 border-t-2 border-dashed" aria-hidden="true" />
              Previsto
            </span>
          </div>
        </div>
        <CumulativeChart
          v-if="chart"
          :actual="chart.actual"
          :forecast="chart.forecast"
          :last-day="chart.lastDay"
          :today="chart.today"
        />
      </section>

      <section class="bg-card flex flex-col gap-4 rounded-lg border p-6">
        <div class="flex items-center justify-between">
          <h2 class="text-base font-semibold">Gastos por categoria</h2>
          <RouterLink
            :to="{ name: 'reports' }"
            class="text-primary-text text-sm font-semibold hover:underline"
          >
            Detalhes
          </RouterLink>
        </div>
        <p v-if="!dashboard.spending_by_category.length" class="text-muted-foreground text-sm">
          Nenhum gasto neste mês.
        </p>
        <div v-else class="flex flex-wrap items-center gap-5">
          <DonutChart
            :segments="
              dashboard.spending_by_category.map((item) => ({
                name: item.name,
                color: item.color,
                value: Number(item.amount),
              }))
            "
            :label="formatCurrency(donutTotal).replace(/,\d{2}$/, '')"
          />
          <ul class="flex min-w-36 flex-1 flex-col gap-2 text-[13px]">
            <li
              v-for="item in dashboard.spending_by_category.slice(0, 7)"
              :key="item.name"
              class="flex items-center gap-2"
            >
              <CategoryLabel
                :name="item.name"
                :color="item.color"
                class="text-muted-foreground flex-1"
              />
              <MoneyAmount :amount="Number(item.amount)" class="font-semibold" />
            </li>
          </ul>
        </div>
      </section>
    </div>

    <div class="grid gap-4 lg:grid-cols-2">
      <section class="bg-card flex flex-col gap-4 rounded-lg border p-6">
        <div class="flex items-center justify-between">
          <h2 class="text-base font-semibold">Orçamento do mês</h2>
          <RouterLink
            :to="{ name: 'planning', query: { tab: 'budgets' } }"
            class="text-primary-text text-sm font-semibold hover:underline"
          >
            Ajustar limites
          </RouterLink>
        </div>
        <p v-if="!budgets?.length" class="text-muted-foreground text-sm">
          Defina limites por categoria em Planejamento para acompanhar o ritmo do mês.
        </p>
        <BudgetBar
          v-for="budget in budgets"
          :key="budget.category.id"
          :name="budget.category.name"
          :color="budget.category.color"
          :spent="Number(budget.spent)"
          :limit="Number(budget.monthly_limit)"
          :month-progress="monthProgressOf(month)"
        />
      </section>

      <section class="bg-card flex flex-col gap-1 rounded-lg border px-6 pt-6 pb-3">
        <div class="flex items-center justify-between pb-2">
          <h2 class="text-base font-semibold">Contas do mês</h2>
          <RouterLink
            :to="{ name: 'planning' }"
            class="text-primary-text text-sm font-semibold hover:underline"
          >
            Ver planejamento
          </RouterLink>
        </div>
        <p v-if="!dashboard.planned.length" class="text-muted-foreground pb-3 text-sm">
          Nenhuma conta planejada para este mês.
        </p>
        <div
          v-for="item in dashboard.planned.slice(0, 6)"
          :key="`${item.entry_id}-${item.date}`"
          class="flex items-center gap-3.5 border-b py-2.5 last:border-b-0"
        >
          <span
            class="flex w-11 shrink-0 flex-col rounded-[10px] border py-1 text-center"
            aria-hidden="true"
          >
            <span class="tabular text-base font-bold">{{ item.date.slice(8, 10) }}</span>
          </span>
          <span class="min-w-0 flex-1 truncate text-sm font-medium">{{ item.name }}</span>
          <PlannedStatusBadge :status="item.status" :date="item.date" />
          <MoneyAmount
            :amount="Number(item.amount)"
            :direction="item.direction === 'in' ? 'in' : undefined"
            class="w-28 text-right text-sm font-semibold"
          />
        </div>
      </section>
    </div>

    <section class="bg-card overflow-hidden rounded-lg border">
      <div class="flex items-center justify-between px-6 py-5">
        <h2 class="text-base font-semibold">Últimas transações</h2>
        <RouterLink
          :to="{ name: 'transactions' }"
          class="text-primary-text text-sm font-semibold hover:underline"
        >
          Ver todas
        </RouterLink>
      </div>
      <p v-if="!recent?.length" class="text-muted-foreground border-t px-6 py-5 text-sm">
        Nenhuma transação ainda.
      </p>
      <RouterLink
        v-for="transaction in recent"
        :key="transaction.id"
        :to="{ name: 'transactions', query: { open: transaction.id } }"
        class="hover:bg-muted flex items-center gap-3.5 border-t px-6 py-3"
      >
        <span
          class="flex size-9 shrink-0 items-center justify-center rounded-[10px] text-xs font-bold text-white"
          :style="{ background: transaction.category?.color ?? '#A8A29E' }"
          aria-hidden="true"
        >
          {{ transaction.category ? transaction.description.slice(0, 2).toUpperCase() : '?' }}
        </span>
        <span class="flex min-w-0 flex-1 flex-col gap-0.5">
          <span class="truncate text-sm font-medium">{{ transaction.description }}</span>
          <span class="text-subtle truncate text-xs">
            {{ formatShortDate(transaction.date) }}
            <template v-if="transaction.account"> · {{ transaction.account.name }}</template>
            · {{ transaction.category?.name ?? 'Sem categoria' }}
          </span>
        </span>
        <MoneyAmount
          :amount="Number(transaction.amount)"
          :direction="transaction.direction"
          :muted="transaction.is_transfer"
          class="text-sm font-semibold"
        />
      </RouterLink>
    </section>

    <p class="text-subtle flex items-center gap-2 text-xs">
      <ShieldCheck class="size-3.5" aria-hidden="true" />
      Dados lidos via Open Finance (Pluggy). <Landmark class="size-3.5" aria-hidden="true" />
      {{ dashboard.balances.accounts_count }} contas conectadas.
    </p>
  </template>
</template>
