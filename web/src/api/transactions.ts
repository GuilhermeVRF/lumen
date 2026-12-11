import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, type MaybeRefOrGetter, toValue } from 'vue'

import type { Category } from './categories'
import { apiDelete, apiGet, apiPatch, apiPost } from './client'
import type { AccountType } from './pluggy'

export type Direction = 'in' | 'out'
export type TransferFilter = 'include' | 'exclude' | 'only'
export type CategorySource = 'user' | 'rule' | 'mapping' | 'transfer'

export interface Transaction {
  id: number
  date: string
  description: string
  amount: string
  direction: Direction
  status: 'pending' | 'posted'
  source: 'manual' | 'pluggy'
  category: Category | null
  category_source: CategorySource | null
  account: { id: number; name: string; type: AccountType } | null
  merchant_name: string | null
  is_transfer: boolean
  transfer_locked: boolean
  notes: string | null
}

export interface TransactionFilters {
  month?: string
  direction?: Direction
  category_id?: number
  uncategorized?: boolean
  account_id?: number
  q?: string
  transfers?: TransferFilter
}

export interface TransactionSummary {
  count: number
  income: string
  expense: string
  outside_totals: number
}

export interface TransactionInput {
  date: string
  description: string
  amount: string
  direction: Direction
  category_id: number | null
  notes?: string | null
}

export type TransactionPatch = Partial<{
  category_id: number | null
  is_transfer: boolean
  notes: string | null
}>

interface TransactionPage {
  items: Transaction[]
  next_cursor: string | null
}

export const TRANSACTIONS_KEY = ['transactions'] as const
const PAGE_SIZE = 50

export function toQuery(filters: TransactionFilters, extra: Record<string, string> = {}): string {
  const params = new URLSearchParams(extra)
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== '' && value !== false) params.set(key, String(value))
  }
  const query = params.toString()
  return query ? `?${query}` : ''
}

export function useTransactions(filters: MaybeRefOrGetter<TransactionFilters>) {
  return useInfiniteQuery({
    queryKey: computed(() => [...TRANSACTIONS_KEY, 'list', toValue(filters)]),
    queryFn: ({ pageParam }) =>
      apiGet<TransactionPage>(
        `/transactions${toQuery(toValue(filters), {
          limit: String(PAGE_SIZE),
          ...(pageParam ? { cursor: pageParam } : {}),
        })}`,
      ),
    initialPageParam: '',
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  })
}

export function useTransactionSummary(filters: MaybeRefOrGetter<TransactionFilters>) {
  return useQuery({
    queryKey: computed(() => [...TRANSACTIONS_KEY, 'summary', toValue(filters)]),
    queryFn: () => apiGet<TransactionSummary>(`/transactions/summary${toQuery(toValue(filters))}`),
  })
}

export function useRecentTransactions(limit: number) {
  return useQuery({
    queryKey: [...TRANSACTIONS_KEY, 'recent', limit],
    queryFn: async () => (await apiGet<TransactionPage>(`/transactions?limit=${limit}`)).items,
  })
}

/** A transaction edit changes totals, charts and budgets: refetch everything. */
function useInvalidateAll() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries()
}

export function useUpdateTransaction() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: ({ id, patch }: { id: number; patch: TransactionPatch }) =>
      apiPatch<Transaction>(`/transactions/${id}`, patch),
    onSuccess: invalidate,
  })
}

export function useCreateTransaction() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (input: TransactionInput) => apiPost<Transaction>('/transactions', input),
    onSuccess: invalidate,
  })
}

export function useDeleteTransaction() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (id: number) => apiDelete(`/transactions/${id}`),
    onSuccess: invalidate,
  })
}
