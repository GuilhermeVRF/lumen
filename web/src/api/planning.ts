import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, type MaybeRefOrGetter, toValue } from 'vue'

import type { Category } from './categories'
import { apiDelete, apiGet, apiPatch, apiPost, apiPut } from './client'
import type { OccurrenceStatus } from './dashboard'
import type { Direction } from './transactions'

export type Frequency = 'once' | 'weekly' | 'monthly' | 'yearly'

export interface PlannedEntry {
  id: number
  name: string
  amount: string
  direction: Direction
  category: Category | null
  start_date: string
  frequency: Frequency
  interval: number
  count: number | null
  until: string | null
  is_active: boolean
  notes: string | null
  next_occurrence: string | null
}

export interface PlannedEntryInput {
  name: string
  amount: string
  direction: Direction
  category_id: number | null
  start_date: string
  frequency: Frequency
  interval: number
  count: number | null
  until: string | null
}

export interface TransactionBrief {
  id: number
  date: string
  description: string
  amount: string
  direction: Direction
  account_name: string | null
}

export interface Occurrence {
  entry_id: number
  name: string
  amount: string
  direction: Direction
  category: Category | null
  frequency: Frequency
  date: string
  index: number
  total: number | null
  status: OccurrenceStatus
  payment: { transaction: TransactionBrief | null } | null
  suggestions: TransactionBrief[]
}

export interface PlanningMonth {
  month: string
  totals: {
    planned_expense: string
    settled_expense: string
    open_expense: string
    planned_income: string
    settled_income: string
  }
  occurrences: Occurrence[]
}

export interface Budget {
  category: Category
  monthly_limit: string
  spent: string
  planned_remaining: string
}

export function usePlanningMonth(month: MaybeRefOrGetter<string>) {
  return useQuery({
    queryKey: computed(() => ['planning', toValue(month)]),
    queryFn: () => apiGet<PlanningMonth>(`/planning?month=${toValue(month)}`),
  })
}

export function usePlannedEntries() {
  return useQuery({
    queryKey: ['planned-entries'],
    queryFn: () => apiGet<PlannedEntry[]>('/planned-entries'),
  })
}

export function useBudgets(month: MaybeRefOrGetter<string>) {
  return useQuery({
    queryKey: computed(() => ['budgets', toValue(month)]),
    queryFn: () => apiGet<Budget[]>(`/budgets?month=${toValue(month)}`),
  })
}

/** Planning changes ripple into the dashboard forecast and budgets. */
function useInvalidateAll() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries()
}

export function useSavePlannedEntry() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: ({ id, ...input }: PlannedEntryInput & { id?: number }) =>
      id
        ? apiPatch<PlannedEntry>(`/planned-entries/${id}`, input)
        : apiPost<PlannedEntry>('/planned-entries', input),
    onSuccess: invalidate,
  })
}

export function useDeletePlannedEntry() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (id: number) => apiDelete(`/planned-entries/${id}`),
    onSuccess: invalidate,
  })
}

export function useMarkPaid() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (args: { entryId: number; date: string; transactionId: number | null }) =>
      apiPut<void>(`/planned-entries/${args.entryId}/occurrences/${args.date}/payment`, {
        transaction_id: args.transactionId,
      }),
    onSuccess: invalidate,
  })
}

export function useUnmarkPaid() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (args: { entryId: number; date: string }) =>
      apiDelete(`/planned-entries/${args.entryId}/occurrences/${args.date}/payment`),
    onSuccess: invalidate,
  })
}

export function useSaveBudget() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (args: { categoryId: number; monthlyLimit: string }) =>
      apiPut<Budget>(`/budgets/${args.categoryId}`, { monthly_limit: args.monthlyLimit }),
    onSuccess: invalidate,
  })
}

export function useDeleteBudget() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (categoryId: number) => apiDelete(`/budgets/${categoryId}`),
    onSuccess: invalidate,
  })
}
