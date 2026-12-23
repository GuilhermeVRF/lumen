import { describe, expect, it } from 'vitest'

import { budgetTone, monthProgress } from './budget'

describe('budgetTone', () => {
  it.each([
    ['in pace', 385.85, 1200, 0.32, 'ok'],
    ['slightly ahead but within margin', 253.4, 600, 0.32, 'ok'],
    ['well ahead of the month', 77.8, 120, 0.32, 'ahead'],
    ['past the limit', 438, 400, 0.32, 'over'],
    ['exactly at the limit on the last day', 400, 400, 1, 'ok'],
  ])('is %s', (_label, spent, limit, progress, expected) => {
    expect(budgetTone(spent, limit, progress)).toBe(expected)
  })
})

describe('monthProgress', () => {
  it('counts the current day as elapsed', () => {
    expect(monthProgress(new Date(2026, 11, 10))).toBeCloseTo(10 / 31)
  })

  it('reaches 1 on the last day of the month', () => {
    expect(monthProgress(new Date(2026, 1, 28))).toBe(1)
  })
})
