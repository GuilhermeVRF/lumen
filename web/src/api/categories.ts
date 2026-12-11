import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { apiDelete, apiGet, apiPatch, apiPost } from './client'

export type CategoryKind = 'expense' | 'income' | 'transfer'

export interface Category {
  id: number
  name: string
  color: string
  kind: CategoryKind
}

export interface CategoryInput {
  name: string
  color: string
  kind: CategoryKind
}

export const CATEGORIES_KEY = ['categories'] as const

export function useCategories() {
  return useQuery({
    queryKey: CATEGORIES_KEY,
    queryFn: () => apiGet<Category[]>('/categories'),
    staleTime: 60_000,
  })
}

/** Category changes affect almost every screen; refetch everything afterwards. */
function useInvalidateAll() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries()
}

export function useSaveCategory() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: ({ id, ...input }: CategoryInput & { id?: number }) =>
      id ? apiPatch<Category>(`/categories/${id}`, input) : apiPost<Category>('/categories', input),
    onSuccess: invalidate,
  })
}

export function useDeleteCategory() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (id: number) => apiDelete(`/categories/${id}`),
    onSuccess: invalidate,
  })
}
