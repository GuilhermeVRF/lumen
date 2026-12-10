import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { apiGet, apiPost } from './client'

export interface User {
  id: number
  email: string
  name: string
}

export interface Credentials {
  email: string
  password: string
  remember: boolean
}

export const ME_QUERY_KEY = ['auth', 'me'] as const

export function fetchMe(): Promise<User> {
  return apiGet<User>('/auth/me')
}

export function useMe() {
  return useQuery({ queryKey: ME_QUERY_KEY, queryFn: fetchMe, staleTime: Infinity })
}

export function useLogin() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (credentials: Credentials) => apiPost<User>('/auth/login', credentials),
    onSuccess: (user) => queryClient.setQueryData(ME_QUERY_KEY, user),
  })
}

export function useLogout() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => apiPost<void>('/auth/logout'),
    onSettled: () => queryClient.clear(),
  })
}
