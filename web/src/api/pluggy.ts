import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import { apiDelete, apiGet, apiPost } from './client'

export type AccountType = 'BANK' | 'CREDIT'

export interface Account {
  id: number
  type: AccountType
  subtype: string | null
  name: string
  number: string | null
  currency: string
  balance: string
  credit_limit: string | null
  available_credit_limit: string | null
  balance_due_date: string | null
}

export interface BankConnection {
  id: number
  pluggy_item_id: string
  connector_name: string
  connector_image_url: string | null
  connector_color: string | null
  /** Pluggy item status: UPDATED, UPDATING, LOGIN_ERROR, OUTDATED, WAITING_USER_INPUT… */
  status: string
  execution_status: string | null
  error_code: string | null
  error_message: string | null
  consent_expires_at: string | null
  pluggy_updated_at: string | null
  last_synced_at: string | null
  accounts: Account[]
}

export interface SyncResult {
  item: BankConnection
  created: number
  updated: number
  deleted: number
}

export interface ConnectToken {
  access_token: string
  include_sandbox: boolean
}

const ITEMS_KEY = ['pluggy', 'items'] as const

/** Connections whose consent or login broke and need the user to authorize again. */
export function needsReconnect(connection: BankConnection): boolean {
  return ['LOGIN_ERROR', 'OUTDATED', 'WAITING_USER_INPUT'].includes(connection.status)
}

export function createConnectToken(itemId?: number): Promise<ConnectToken> {
  return apiPost<ConnectToken>('/pluggy/connect-token', { item_id: itemId ?? null })
}

export function useBankConnections() {
  return useQuery({ queryKey: ITEMS_KEY, queryFn: () => apiGet<BankConnection[]>('/pluggy/items') })
}

/** Invalidate everything that shows imported data after a connection changes. */
function useRefreshAfterSync() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries()
}

export function useRegisterConnection() {
  const refresh = useRefreshAfterSync()
  return useMutation({
    mutationFn: (pluggyItemId: string) =>
      apiPost<SyncResult>('/pluggy/items', { pluggy_item_id: pluggyItemId }),
    onSuccess: refresh,
  })
}

export function useSyncConnection() {
  const refresh = useRefreshAfterSync()
  return useMutation({
    mutationFn: (id: number) => apiPost<SyncResult>(`/pluggy/items/${id}/sync`),
    onSuccess: refresh,
  })
}

export function useDeleteConnection() {
  const refresh = useRefreshAfterSync()
  return useMutation({
    mutationFn: (id: number) => apiDelete(`/pluggy/items/${id}`),
    onSuccess: refresh,
  })
}
