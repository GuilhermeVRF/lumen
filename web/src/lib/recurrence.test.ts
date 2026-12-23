import { describe, expect, it } from 'vitest'

import { scheduleLabel, upcomingDates } from './recurrence'

const monthly = {
  start: '2027-01-31',
  frequency: 'monthly' as const,
  interval: 1,
  count: null,
  until: null,
}

describe('upcomingDates', () => {
  it('falls on the last day of short months and comes back to the 31st', () => {
    expect(upcomingDates(monthly, '2027-01-01', 4)).toEqual([
      '2027-01-31',
      '2027-02-28',
      '2027-03-31',
      '2027-04-30',
    ])
  })

  it('starts from the given date and stops at count', () => {
    const installments = { ...monthly, start: '2026-09-20', count: 10 }
    expect(upcomingDates(installments, '2027-06-01', 5)).toEqual(['2027-06-20'])
  })

  it('respects weekly intervals and the end date', () => {
    const schedule = {
      start: '2027-01-04',
      frequency: 'weekly' as const,
      interval: 2,
      count: null,
      until: '2027-02-01',
    }
    expect(upcomingDates(schedule, '2027-01-01', 10)).toEqual([
      '2027-01-04',
      '2027-01-18',
      '2027-02-01',
    ])
  })

  it('handles single and yearly entries', () => {
    expect(upcomingDates({ ...monthly, frequency: 'once' }, '2027-01-01', 3)).toEqual([
      '2027-01-31',
    ])
    expect(
      upcomingDates({ ...monthly, start: '2028-02-29', frequency: 'yearly' }, '2028-01-01', 2),
    ).toEqual(['2028-02-29', '2029-02-28'])
  })
})

describe('scheduleLabel', () => {
  it.each([
    [{ start: '2026-09-15', frequency: 'monthly' as const, interval: 1 }, 'Mensal · todo dia 15'],
    [{ start: '2026-09-15', frequency: 'weekly' as const, interval: 2 }, 'A cada 2 semanas'],
    [{ start: '2026-09-15', frequency: 'once' as const, interval: 1 }, 'Única'],
  ])('labels %o as %s', (schedule, expected) => {
    expect(scheduleLabel(schedule)).toBe(expected)
  })

  it('shows installments when the series has a count', () => {
    const schedule = { start: '2026-09-20', frequency: 'monthly' as const, interval: 1 }
    expect(scheduleLabel(schedule, { index: 4, total: 10 })).toBe('Parcela 4 de 10')
  })
})
