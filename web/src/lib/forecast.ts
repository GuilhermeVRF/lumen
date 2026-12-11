export interface ChartPoint {
  day: number
  value: number
}

export interface PendingMovement {
  /** Day of the month it is due; late ones (before today) are moved to today. */
  day: number
  /** Positive for income, negative for bills. */
  amount: number
}

/**
 * Dashed "forecast" line of the month result: starts at today's actual result and
 * steps by each planned movement not settled yet, until the last day of the month.
 */
export function forecastLine(
  todayValue: number,
  todayDay: number,
  lastDay: number,
  pending: PendingMovement[],
): ChartPoint[] {
  const byDay = new Map<number, number>()
  for (const movement of pending) {
    const day = Math.min(Math.max(movement.day, todayDay), lastDay)
    byDay.set(day, (byDay.get(day) ?? 0) + movement.amount)
  }
  const points: ChartPoint[] = [{ day: todayDay, value: todayValue + (byDay.get(todayDay) ?? 0) }]
  let value = points[0]!.value
  for (const day of [...byDay.keys()].filter((key) => key > todayDay).sort((a, b) => a - b)) {
    points.push({ day, value })
    value += byDay.get(day)!
    points.push({ day, value })
  }
  if (points.at(-1)!.day < lastDay) points.push({ day: lastDay, value })
  return points
}
