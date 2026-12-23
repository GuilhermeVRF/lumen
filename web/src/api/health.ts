import { useQuery } from '@tanstack/vue-query'

import { apiGet } from './client'

export interface Health {
  status: 'ok' | 'degraded'
  database: 'ok' | 'unavailable'
}

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: () => apiGet<Health>('/health'),
    refetchInterval: 30_000,
  })
}
