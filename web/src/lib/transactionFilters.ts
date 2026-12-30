import type { LocationQuery, LocationQueryRaw } from 'vue-router'

import type { Direction, TransactionFilters } from '@/api/transactions'

/** What the user picked on the Transactions screen, independent of the URL and the API. */
export interface FilterState {
  direction: Direction | 'all'
  accountId: number | null
  categoryId: number | null
  uncategorized: boolean
  outsideTotals: boolean
}

export const EMPTY_FILTERS: FilterState = {
  direction: 'all',
  accountId: null,
  categoryId: null,
  uncategorized: false,
  outsideTotals: false,
}

/** Query keys owned by the filters; anything else in the URL (month, open) is left alone. */
const KEYS = ['tipo', 'conta', 'categoria', 'sem-categoria', 'fora-dos-totais'] as const

const DIRECTION_BY_SLUG: Record<string, Direction> = { entradas: 'in', saidas: 'out' }
const SLUG_BY_DIRECTION: Record<Direction, string> = { in: 'entradas', out: 'saidas' }

function single(value: LocationQuery[string]): string | null {
  const first = Array.isArray(value) ? value[0] : value
  return first ?? null
}

function positiveId(value: LocationQuery[string]): number | null {
  const id = Number(single(value))
  return Number.isInteger(id) && id > 0 ? id : null
}

/** Read the filters from the URL, ignoring values that don't make sense. */
export function filtersFromQuery(query: LocationQuery): FilterState {
  return {
    direction: DIRECTION_BY_SLUG[single(query.tipo) ?? ''] ?? 'all',
    accountId: positiveId(query.conta),
    categoryId: positiveId(query.categoria),
    uncategorized: single(query['sem-categoria']) === '1',
    outsideTotals: single(query['fora-dos-totais']) === '1',
  }
}

/** The URL query for ``state``, keeping the keys that don't belong to the filters. */
export function queryWithFilters(query: LocationQuery, state: FilterState): LocationQueryRaw {
  const next: LocationQueryRaw = { ...query }
  for (const key of KEYS) delete next[key]
  if (state.direction !== 'all') next.tipo = SLUG_BY_DIRECTION[state.direction]
  if (state.accountId !== null) next.conta = String(state.accountId)
  if (state.categoryId !== null) next.categoria = String(state.categoryId)
  if (state.uncategorized) next['sem-categoria'] = '1'
  if (state.outsideTotals) next['fora-dos-totais'] = '1'
  return next
}

/**
 * The API filters for ``state``.
 *
 * Picking a direction hides transfers (they are neither income nor spending), unless the
 * user asked for the ones outside the totals.
 */
export function toApiFilters(
  state: FilterState,
  month: string,
  search: string,
): TransactionFilters {
  return {
    month,
    q: search.trim() || undefined,
    direction: state.direction === 'all' ? undefined : state.direction,
    transfers: state.outsideTotals ? 'only' : state.direction === 'all' ? 'include' : 'exclude',
    uncategorized: state.uncategorized || undefined,
    account_id: state.accountId ?? undefined,
    category_id: state.categoryId ?? undefined,
  }
}

/** How many filters inside the "Filtros" panel are on (direction lives outside it). */
export function panelFilterCount(state: FilterState): number {
  return [
    state.accountId !== null,
    state.categoryId !== null,
    state.uncategorized,
    state.outsideTotals,
  ].filter(Boolean).length
}
