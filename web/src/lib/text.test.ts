import { describe, expect, it } from 'vitest'

import { pluralize } from './text'

describe('pluralize', () => {
  it.each([
    [0, '0 transações'],
    [1, '1 transação'],
    [2, '2 transações'],
  ])('writes %i as %s', (count, expected) => {
    expect(pluralize(count, 'transação', 'transações')).toBe(expected)
  })
})
