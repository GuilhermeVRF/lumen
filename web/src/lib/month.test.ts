import { describe, expect, it } from 'vitest'

import { currentMonthKey, isMonthKey, monthProgressOf, shiftMonth } from './month'

describe('month keys', () => {
  it('formats the current month', () => {
    expect(currentMonthKey(new Date(2026, 11, 10))).toBe('2026-12')
  })

  it.each([
    ['2026-12', 1, '2027-01'],
    ['2026-01', -1, '2025-12'],
    ['2026-12', -12, '2025-12'],
  ])('shifts %s by %i to %s', (key, delta, expected) => {
    expect(shiftMonth(key, delta)).toBe(expected)
  })

  it.each([
    ['2026-12', true],
    ['2026-13', false],
    ['2026-1', false],
    [undefined, false],
  ])('validates %s as %s', (value, expected) => {
    expect(isMonthKey(value)).toBe(expected)
  })

  it('measures progress of past, current and future months', () => {
    const today = new Date(2026, 11, 10)
    expect(monthProgressOf('2026-11', today)).toBe(1)
    expect(monthProgressOf('2026-12', today)).toBeCloseTo(10 / 31)
    expect(monthProgressOf('2027-01', today)).toBe(0)
  })
})
