/** Month keys are "YYYY-MM" strings, the format the API uses. */

export function currentMonthKey(today: Date = new Date()): string {
  return `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`
}

export function isMonthKey(value: unknown): value is string {
  return typeof value === 'string' && /^\d{4}-(0[1-9]|1[0-2])$/.test(value)
}

export function shiftMonth(monthKey: string, delta: number): string {
  const [year, month] = monthKey.split('-').map(Number) as [number, number]
  const index = year * 12 + (month - 1) + delta
  return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, '0')}`
}

/** Number of days in the month and how many of them have passed on `today` (0–1). */
export function monthProgressOf(monthKey: string, today: Date = new Date()): number {
  const current = currentMonthKey(today)
  if (monthKey < current) return 1
  if (monthKey > current) return 0
  const [year, month] = monthKey.split('-').map(Number) as [number, number]
  return today.getDate() / new Date(year, month, 0).getDate()
}
