export type BudgetTone = 'ok' | 'ahead' | 'over'

/** How far spending may run ahead of the month before the bar turns amber. */
const AHEAD_MARGIN = 0.2

/**
 * Classify a category budget against how much of the month has passed.
 *
 * @param spent amount spent so far
 * @param limit monthly limit (must be positive)
 * @param monthProgress share of the month elapsed, from 0 to 1
 */
export function budgetTone(spent: number, limit: number, monthProgress: number): BudgetTone {
  const used = spent / limit
  if (used > 1) return 'over'
  if (used > monthProgress + AHEAD_MARGIN) return 'ahead'
  return 'ok'
}

/** Share of the month elapsed on `date`, counting the day itself. */
export function monthProgress(date: Date): number {
  const daysInMonth = new Date(date.getFullYear(), date.getMonth() + 1, 0).getDate()
  return date.getDate() / daysInMonth
}
