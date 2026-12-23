import { describe, expect, it } from 'vitest'

import {
  formatCompact,
  formatCurrency,
  formatDateTime,
  formatMonth,
  formatShortDate,
  formatSignedCurrency,
  formatVariation,
  parseAmount,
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

describe('formatDateTime', () => {
  it('shows timestamps in Brazil time', () => {
    expect(formatDateTime('2026-12-10T12:12:00Z')).toBe('10/12/2026, 09:12')
  })

  it('can drop the time of a timestamp', () => {
    expect(formatDateTime('2026-12-11T01:00:00Z', false)).toBe('10/12/2026')
  })

  it('keeps plain dates on their calendar day', () => {
    expect(formatDateTime('2026-12-12')).toBe('12/12/2026')
  })
})

describe('formatCompact', () => {
  it.each([
    [5423.88, `+5,4${NBSP}mil`],
    [-3000, `\u22123${NBSP}mil`],
    [0, '0'],
    [850, '+850'],
  ])('formats %s as %s', (value, expected) => {
    expect(formatCompact(value)).toBe(expected)
  })
})

describe('parseAmount', () => {
  it.each([
    ['1.234,56', 1234.56],
    ['R$ 18,50', 18.5],
    ['1234.56', 1234.56],
    ['', null],
    ['abc', null],
  ])('parses %j as %s', (text, expected) => {
    expect(parseAmount(text)).toBe(expected)
  })
})
