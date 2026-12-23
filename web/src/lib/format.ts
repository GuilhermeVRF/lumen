export type Direction = 'in' | 'out'

const MINUS_SIGN = '−'

const currencyFormatter = new Intl.NumberFormat('pt-BR', {
  style: 'currency',
  currency: 'BRL',
})

const compactFormatter = new Intl.NumberFormat('pt-BR', {
  notation: 'compact',
  maximumFractionDigits: 1,
})

const percentFormatter = new Intl.NumberFormat('pt-BR', {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
})

const shortDateFormatter = new Intl.DateTimeFormat('pt-BR', {
  day: '2-digit',
  month: '2-digit',
  timeZone: 'UTC',
})

const dateTimeFormatter = new Intl.DateTimeFormat('pt-BR', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'America/Sao_Paulo',
})

const dateFormatter = new Intl.DateTimeFormat('pt-BR', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  timeZone: 'UTC',
})

const monthFormatter = new Intl.DateTimeFormat('pt-BR', {
  month: 'long',
  year: 'numeric',
  timeZone: 'UTC',
})

/** "R$ 1.234,56" — always the absolute value. */
export function formatCurrency(amount: number): string {
  return currencyFormatter.format(Math.abs(amount))
}

/** "+ R$ 650,00" for money in, "− R$ 54,90" for money out. */
export function formatSignedCurrency(amount: number, direction: Direction): string {
  const sign = direction === 'in' ? '+' : MINUS_SIGN
  return `${sign} ${formatCurrency(amount)}`
}

/** "+7,6%" / "−3,3%" / "0,0%" from a ratio where 0.076 means 7.6%. */
export function formatVariation(ratio: number): string {
  const percent = Math.round(ratio * 1000) / 10
  const sign = percent > 0 ? '+' : percent < 0 ? MINUS_SIGN : ''
  return `${sign}${percentFormatter.format(Math.abs(percent))}%`
}

/** "06/12" from an ISO date (YYYY-MM-DD). */
export function formatShortDate(isoDate: string): string {
  return shortDateFormatter.format(new Date(`${isoDate}T00:00:00Z`))
}

/** "Dezembro 2026" from a month key (YYYY-MM). */
export function formatMonth(monthKey: string): string {
  const label = monthFormatter.format(new Date(`${monthKey}-01T00:00:00Z`)).replace(' de ', ' ')
  return label.charAt(0).toUpperCase() + label.slice(1)
}

/**
 * "10/12/2026, 09:12" (Brazil time) for timestamps; "12/12/2026" for plain dates
 * (YYYY-MM-DD, or when ``withTime`` is false).
 */
export function formatDateTime(value: string, withTime = true): string {
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return dateFormatter.format(new Date(`${value}T00:00:00Z`))
  }
  const text = dateTimeFormatter.format(new Date(value))
  return withTime ? text : text.split(',')[0]!
}

/** "+5,4 mil" / "−3 mil" / "0" for chart axes. */
export function formatCompact(value: number): string {
  if (value === 0) return '0'
  const sign = value > 0 ? '+' : MINUS_SIGN
  return `${sign}${compactFormatter.format(Math.abs(value))}`
}

/** "1.234,56", "1234.56" or "18,5" → 1234.56 / 18.5; ``null`` when not a number. */
export function parseAmount(text: string): number | null {
  const cleaned = text.replace(/[R$\s]/g, '')
  const normalized = cleaned.includes(',') ? cleaned.replace(/\./g, '').replace(',', '.') : cleaned
  const value = Number(normalized)
  return normalized !== '' && Number.isFinite(value) ? value : null
}
