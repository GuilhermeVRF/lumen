import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import type { Category } from './categories'
import { apiDelete, apiGet, apiPatch, apiPost, apiPut } from './client'

export type RuleField = 'description' | 'merchant'
export type RuleOperator = 'contains' | 'starts_with' | 'equals'

export interface Rule {
  id: number
  field: RuleField
  operator: RuleOperator
  pattern: string
  category: Category
  mark_as_transfer: boolean
  priority: number
  is_active: boolean
  match_count: number
}

export interface RuleInput {
  field: RuleField
  operator: RuleOperator
  pattern: string
  category_id: number
  mark_as_transfer: boolean
}

export interface RuleSaved {
  rule: Rule
  recategorized: number
}

export interface RulePreview {
  match_count: number
  examples: string[]
}

export interface Mapping {
  pluggy_category_id: string
  name: string
  parent_name: string | null
  transaction_count: number
  category: Category | null
  is_custom: boolean
}

export const RULE_OPERATOR_LABELS: Record<RuleOperator, string> = {
  contains: 'contém',
  starts_with: 'começa com',
  equals: 'é igual a',
}

export const RULE_FIELD_LABELS: Record<RuleField, string> = {
  description: 'Descrição',
  merchant: 'Estabelecimento',
}

export function useRules() {
  return useQuery({ queryKey: ['rules'], queryFn: () => apiGet<Rule[]>('/category-rules') })
}

export function previewRule(field: RuleField, operator: RuleOperator, pattern: string) {
  const query = new URLSearchParams({ field, operator, pattern })
  return apiGet<RulePreview>(`/category-rules/preview?${query}`)
}

export function useMappings() {
  return useQuery({
    queryKey: ['mappings'],
    queryFn: () => apiGet<Mapping[]>('/category-mappings'),
  })
}

/** Rules and mappings recategorize transactions: refetch everything afterwards. */
function useInvalidateAll() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries()
}

export function useSaveRule() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: ({ id, ...input }: Partial<RuleInput> & { id?: number; is_active?: boolean }) =>
      id
        ? apiPatch<RuleSaved>(`/category-rules/${id}`, input)
        : apiPost<RuleSaved>('/category-rules', input),
    onSuccess: invalidate,
  })
}

export function useDeleteRule() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (id: number) => apiDelete(`/category-rules/${id}`),
    onSuccess: invalidate,
  })
}

export function useReorderRules() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (ruleIds: number[]) =>
      apiPut<Rule[]>('/category-rules/order', { rule_ids: ruleIds }),
    onSuccess: invalidate,
  })
}

export function useSetMapping() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (args: { pluggyCategoryId: string; categoryId: number | null | 'default' }) =>
      args.categoryId === 'default'
        ? apiDelete(`/category-mappings/${args.pluggyCategoryId}`)
        : apiPut(`/category-mappings/${args.pluggyCategoryId}`, { category_id: args.categoryId }),
    onSuccess: invalidate,
  })
}
