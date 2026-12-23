import { useQuery } from '@tanstack/vue-query'
import { computed, type MaybeRefOrGetter, toValue } from 'vue'

import { apiGet } from './client'

export interface MonthTotals {
  month: string
  income: string
  expense: string
}

export interface CategoryReport {
  months: string[]
  rows: { category_id: number | null; name: string; color: string; amounts: string[] }[]
}

export function useMonthlyReport(months: MaybeRefOrGetter<number>) {
  return useQuery({
    queryKey: computed(() => ['reports', 'monthly', toValue(months)]),
    queryFn: () => apiGet<MonthTotals[]>(`/reports/monthly?months=${toValue(months)}`),
  })
}

export function useCategoryReport(months: number) {
  return useQuery({
    queryKey: ['reports', 'categories', months],
    queryFn: () => apiGet<CategoryReport>(`/reports/categories?months=${months}`),
  })
}
