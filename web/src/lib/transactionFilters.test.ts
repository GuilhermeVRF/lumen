import { describe, expect, it } from 'vitest'

import {
  EMPTY_FILTERS,
  filtersFromQuery,
  panelFilterCount,
  queryWithFilters,
  toApiFilters,
} from './transactionFilters'

describe('filters in the URL', () => {
  it('reads every filter', () => {
    expect(
      filtersFromQuery({
        tipo: 'saidas',
        conta: '2',
        categoria: '9',
        'sem-categoria': '1',
        'fora-dos-totais': '1',
      }),
    ).toEqual({
      direction: 'out',
      accountId: 2,
      categoryId: 9,
      uncategorized: true,
      outsideTotals: true,
    })
  })

  it('ignores values that make no sense', () => {
    expect(filtersFromQuery({ tipo: 'todas', conta: 'abc', categoria: '-3' })).toEqual(
      EMPTY_FILTERS,
    )
  })

  it('round-trips and keeps the keys it does not own', () => {
    const state = { ...EMPTY_FILTERS, direction: 'in' as const, categoryId: 4 }
    const query = queryWithFilters({ month: '2026-12', open: '7', conta: '2' }, state)

    expect(query).toEqual({ month: '2026-12', open: '7', tipo: 'entradas', categoria: '4' })
    expect(filtersFromQuery(query as Record<string, string>)).toEqual(state)
  })
})

describe('API filters', () => {
  it('includes transfers when nothing is picked', () => {
    expect(toApiFilters(EMPTY_FILTERS, '2026-12', '  ')).toEqual({
      month: '2026-12',
      q: undefined,
      direction: undefined,
      transfers: 'include',
      uncategorized: undefined,
      account_id: undefined,
      category_id: undefined,
    })
  })

  it('hides transfers when a direction is picked', () => {
    const filters = toApiFilters({ ...EMPTY_FILTERS, direction: 'out' }, '2026-12', 'uber')

    expect(filters).toMatchObject({ direction: 'out', transfers: 'exclude', q: 'uber' })
  })

  it('combines a direction with uncategorized and outside the totals', () => {
    const state = { ...EMPTY_FILTERS, direction: 'out' as const, uncategorized: true }

    expect(toApiFilters(state, '2026-12', '')).toMatchObject({
      direction: 'out',
      uncategorized: true,
      transfers: 'exclude',
    })
    expect(toApiFilters({ ...state, outsideTotals: true }, '2026-12', '').transfers).toBe('only')
  })
})

describe('panel badge', () => {
  it('counts only the filters inside the panel', () => {
    expect(panelFilterCount({ ...EMPTY_FILTERS, direction: 'out' })).toBe(0)
    expect(panelFilterCount({ ...EMPTY_FILTERS, accountId: 2, uncategorized: true })).toBe(2)
  })
})
