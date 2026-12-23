<script setup lang="ts">
import { ChartColumn } from '@lucide/vue'
import { computed, ref } from 'vue'

import { useCategoryReport, useMonthlyReport } from '@/api/reports'
import MonthlyBars from '@/components/charts/MonthlyBars.vue'
import CategoryLabel from '@/components/lumen/CategoryLabel.vue'
import EmptyState from '@/components/lumen/EmptyState.vue'
import KpiCard from '@/components/lumen/KpiCard.vue'
import MoneyAmount from '@/components/lumen/MoneyAmount.vue'
import { Skeleton } from '@/components/ui/skeleton'
import PageHeader from '@/layout/PageHeader.vue'
import { formatCurrency, formatVariation } from '@/lib/format'
import { currentMonthKey } from '@/lib/month'

const PERIODS = [6, 12] as const

const months = ref<(typeof PERIODS)[number]>(12)
const { data: monthly, isPending } = useMonthlyReport(months)
const { data: byCategory } = useCategoryReport(3)

const shortMonth = new Intl.DateTimeFormat('pt-BR', { month: 'short', timeZone: 'UTC' })
const longMonth = new Intl.DateTimeFormat('pt-BR', { month: 'long', timeZone: 'UTC' })
const monthName = (key: string, format: Intl.DateTimeFormat) =>
  format.format(new Date(`${key}-01T00:00:00Z`)).replace('.', '')
const capitalized = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)

const current = currentMonthKey()

const bars = computed(() =>
  (monthly.value ?? []).map((row) => ({
    label: monthName(row.month, shortMonth),
    income: Number(row.income),
    expense: Number(row.expense),
    partial: row.month === current,
  })),
)

const kpis = computed(() => {
  const rows = monthly.value ?? []
  const income = rows.reduce((sum, row) => sum + Number(row.income), 0)
  const expense = rows.reduce((sum, row) => sum + Number(row.expense), 0)
  // The running month would drag the average down, so only closed months with data count.
  const closed = rows.filter((row) => row.month !== current && Number(row.expense) > 0)
  const average = closed.length
    ? closed.reduce((sum, row) => sum + Number(row.expense), 0) / closed.length
    : null
  return { income, expense, average, saved: income ? (income - expense) / income : null }
})

const hasData = computed(() => kpis.value.income > 0 || kpis.value.expense > 0)

/** Compares the last two closed months (the third column is the running month). */
function delta(amounts: string[]): { text: string; tone: string } {
  const [before, after] = amounts.slice(-3, -1).map(Number) as [number, number]
  if (!before) return { text: '—', tone: 'text-subtle' }
  const ratio = (after - before) / before
  const tone = ratio > 0.0005 ? 'text-expense' : ratio < -0.0005 ? 'text-income' : 'text-subtle'
  return { text: formatVariation(ratio), tone }
}

const deltaLabel = computed(() => {
  const keys = byCategory.value?.months ?? []
  if (keys.length < 3) return 'Variação'
  return `${monthName(keys[1]!, shortMonth)} vs ${monthName(keys[0]!, shortMonth)}`
})
</script>

<template>
  <PageHeader title="Relatórios">
    <template #actions>
      <div
        class="bg-card flex overflow-hidden rounded-[10px] border"
        role="radiogroup"
        aria-label="Período"
      >
        <button
          v-for="period in PERIODS"
          :key="period"
          type="button"
          role="radio"
          :aria-checked="months === period"
          :class="[
            'h-10 cursor-pointer px-4 text-[13px] font-semibold',
            months === period ? 'bg-foreground text-background' : 'text-muted-foreground',
          ]"
          @click="months = period"
        >
          {{ period }} meses
        </button>
      </div>
    </template>
  </PageHeader>

  <div v-if="isPending" class="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
    <Skeleton v-for="index in 4" :key="index" class="h-28 rounded-lg" />
  </div>

  <section v-else-if="!hasData" class="bg-card rounded-lg border">
    <EmptyState
      title="Ainda não há o que comparar"
      description="Os relatórios aparecem quando houver transações nos últimos meses."
    >
      <template #icon><ChartColumn /></template>
    </EmptyState>
  </section>

  <template v-else>
    <div class="grid grid-cols-[repeat(auto-fit,minmax(200px,1fr))] gap-4">
      <KpiCard label="Entradas no período">
        <MoneyAmount :amount="kpis.income" class="text-income" />
      </KpiCard>
      <KpiCard label="Saídas no período">
        <MoneyAmount :amount="kpis.expense" class="text-expense" />
      </KpiCard>
      <KpiCard label="Gasto médio por mês">
        {{ kpis.average === null ? '—' : formatCurrency(kpis.average) }}
        <template #hint>meses fechados</template>
      </KpiCard>
      <KpiCard label="Quanto sobrou">
        {{ kpis.saved === null ? '—' : formatVariation(kpis.saved).replace('+', '') }}
        <template #hint>das entradas</template>
      </KpiCard>
    </div>

    <section class="bg-card flex flex-col gap-4 rounded-lg border p-6">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h2 class="text-base font-semibold">Entradas e saídas por mês</h2>
        <div class="text-muted-foreground flex gap-4 text-xs">
          <span class="flex items-center gap-1.5">
            <span class="bg-income size-2.5 rounded-[3px]" aria-hidden="true" />Entradas
          </span>
          <span class="flex items-center gap-1.5">
            <span class="bg-expense size-2.5 rounded-[3px]" aria-hidden="true" />Saídas
          </span>
        </div>
      </div>
      <MonthlyBars :months="bars" />
      <span class="text-subtle text-xs">
        {{ capitalized(monthName(current, longMonth)) }} aparece mais claro: é o mês em andamento.
      </span>
    </section>

    <section v-if="byCategory?.rows.length" class="bg-card overflow-x-auto rounded-lg border">
      <div class="min-w-[720px]">
        <h2 class="px-6 pt-5 pb-3 text-base font-semibold">Categorias mês a mês</h2>
        <div
          class="text-subtle grid grid-cols-[minmax(0,1fr)_repeat(3,120px)_110px] gap-4 px-6 py-2.5 text-xs font-semibold"
        >
          <span>Categoria</span>
          <span v-for="(key, index) in byCategory.months" :key="key" class="text-right">
            {{ capitalized(monthName(key, longMonth))
            }}{{ index === byCategory.months.length - 1 && key === current ? ' (parcial)' : '' }}
          </span>
          <span class="text-right">{{ deltaLabel }}</span>
        </div>
        <div
          v-for="row in byCategory.rows"
          :key="row.name"
          class="tabular grid h-12 grid-cols-[minmax(0,1fr)_repeat(3,120px)_110px] items-center gap-4 border-t px-6 text-sm"
        >
          <CategoryLabel :name="row.name" :color="row.color" class="font-medium" />
          <MoneyAmount
            v-for="(amount, index) in row.amounts"
            :key="index"
            :amount="Number(amount)"
            :class="['text-right', index === row.amounts.length - 1 ? 'text-muted-foreground' : '']"
          />
          <span :class="['text-right font-semibold', delta(row.amounts).tone]">
            {{ delta(row.amounts).text }}
          </span>
        </div>
      </div>
    </section>
  </template>
</template>
