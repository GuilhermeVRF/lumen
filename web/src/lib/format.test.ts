import { describe, expect, it } from 'vitest'

import {
  formatCurrency,
  formatMonth,
  formatShortDate,
  formatSignedCurrency,
  formatVariation,
} from './format'

const NBSP = ' '

describe('formatCurrency', () => {
  it('formats BRL with thousands separator and comma decimals', () => {
    expect(formatCurrency(16758.47)).toBe(`R$${NBSP}16.758,47`)
  })

  it('drops the sign of negative amounts', () => {
    expect(formatCurrency(-54.9)).toBe(`R$${NBSP}54,90`)
  })
})

describe('formatSignedCurrency', () => {
  it('prefixes money in with a plus sign', () => {
    expect(formatSignedCurrency(650, 'in')).toBe(`+ R$${NBSP}650,00`)
  })

  it('prefixes money out with a true minus sign', () => {
    expect(formatSignedCurrency(54.9, 'out')).toBe(`− R$${NBSP}54,90`)
  })
})

describe('formatVariation', () => {
  it.each([
    [0.076, '+7,6%'],
    [-0.033, '−3,3%'],
    [0, '0,0%'],
    [0.0004, '0,0%'],
  ])('formats %s as %s', (ratio, expected) => {
    expect(formatVariation(ratio)).toBe(expected)
  })
})

describe('dates', () => {
  it('formats an ISO date as day/month', () => {
    expect(formatShortDate('2026-12-06')).toBe('06/12')
  })

  it('formats a month key with a capitalised month name', () => {
    expect(formatMonth('2026-12')).toBe('Dezembro 2026')
  })
})
