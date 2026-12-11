import { describe, expect, it } from 'vitest'

import { forecastLine } from './forecast'

describe('forecastLine', () => {
  it('steps down on each future bill and runs to the end of the month', () => {
    const points = forecastLine(5423.88, 10, 31, [
      { day: 15, amount: -119.9 },
      { day: 20, amount: -189 },
    ])

    expect(points.map((point) => point.day)).toEqual([10, 15, 15, 20, 20, 31])
    expect(points.at(-1)!.value).toBeCloseTo(5423.88 - 119.9 - 189)
  })

  it('applies late bills today', () => {
    const points = forecastLine(1000, 10, 31, [{ day: 8, amount: -142.3 }])

    expect(points[0]).toEqual({ day: 10, value: 857.7 })
  })

  it('is flat when nothing is pending', () => {
    expect(forecastLine(100, 10, 30, [])).toEqual([
      { day: 10, value: 100 },
      { day: 30, value: 100 },
    ])
  })
})
