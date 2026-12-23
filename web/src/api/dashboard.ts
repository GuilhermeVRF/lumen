import { useQuery } from '@tanstack/vue-query'
import { computed, type MaybeRefOrGetter, toValue } from 'vue'

import { apiGet } from './client'
import type { Direction } from './transactions'

export interface Totals {
  income: string
  expense: string
}

export interface Dashboard {
  month: string
  period: { start: string; end: string }
  balances: { accounts: string; credit_cards_open: string; accounts_count: number }
  totals: Totals
  result: string
  forecast_result: string
  comparison: {
    current: { start: string; end: string }
    previous: { start: string; end: string }
    previous_totals: Totals
    income_variation: number | null
    expense_variation: number | null
  }
  spending_by_category: {
    category_id: number | null
    name: string
    color: string
    amount: string
  }[]
  daily: { date: string; income: string; expense: string; cumulative_result: string }[]
  planned: {
    entry_id: number
    name: string
    date: string
    amount: string
    direction: Direction
    status: OccurrenceStatus
  }[]
}

export type OccurrenceStatus = 'paid' | 'suggested' | 'late' | 'open'

export function useDashboard(month: MaybeRefOrGetter<string>) {
  return useQuery({
    queryKey: computed(() => ['dashboard', toValue(month)]),
    queryFn: () => apiGet<Dashboard>(`/dashboard?month=${toValue(month)}`),
  })
}
