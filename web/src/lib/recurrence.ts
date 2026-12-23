import type { Frequency } from '@/api/planning'

export interface ScheduleInput {
  start: string
  frequency: Frequency
  interval: number
  count: number | null
  until: string | null
}

const MAX_STEPS = 2000

/** Due dates (YYYY-MM-DD) on or after `from`, mirroring the API's recurrence rules. */
export function upcomingDates(schedule: ScheduleInput, from: string, limit: number): string[] {
  const dates: string[] = []
  for (let step = 0; step < MAX_STEPS && dates.length < limit; step++) {
    if (schedule.frequency === 'once' && step > 0) break
    if (schedule.count !== null && step >= schedule.count) break
    const day = nthDate(schedule, step)
    if (schedule.until && day > schedule.until) break
    if (day >= from) dates.push(day)
  }
  return dates
}

/** "Mensal · todo dia 15", "A cada 2 semanas", "Parcela 4 de 10"… */
export function scheduleLabel(
  schedule: Pick<ScheduleInput, 'start' | 'frequency' | 'interval'>,
  occurrence?: { index: number; total: number | null },
): string {
  if (occurrence?.total) return `Parcela ${occurrence.index} de ${occurrence.total}`
  const day = Number(schedule.start.slice(8, 10))
  const every = schedule.interval > 1
  switch (schedule.frequency) {
    case 'once':
      return 'Única'
    case 'weekly':
      return every ? `A cada ${schedule.interval} semanas` : 'Semanal'
    case 'monthly':
      return every ? `A cada ${schedule.interval} meses · dia ${day}` : `Mensal · todo dia ${day}`
    case 'yearly':
      return every ? `A cada ${schedule.interval} anos` : 'Anual'
  }
}

function nthDate(schedule: ScheduleInput, step: number): string {
  const offset = step * schedule.interval
  const [year, month, day] = schedule.start.split('-').map(Number) as [number, number, number]
  if (schedule.frequency === 'weekly') {
    const date = new Date(Date.UTC(year, month - 1, day + offset * 7))
    return date.toISOString().slice(0, 10)
  }
  if (schedule.frequency === 'monthly' || schedule.frequency === 'yearly') {
    const months = schedule.frequency === 'yearly' ? offset * 12 : offset
    const index = year * 12 + (month - 1) + months
    const targetYear = Math.floor(index / 12)
    const targetMonth = index % 12
    // Clamp to the month's last day: an entry on the 31st falls on Feb 28/29.
    const lastDay = new Date(Date.UTC(targetYear, targetMonth + 1, 0)).getUTCDate()
    const date = new Date(Date.UTC(targetYear, targetMonth, Math.min(day, lastDay)))
    return date.toISOString().slice(0, 10)
  }
  return schedule.start
}
