import { describe, expect, it } from 'vitest'

import { safeRedirect } from './redirect'

describe('safeRedirect', () => {
  it.each([
    ['/transacoes?month=2026-12', '/transacoes?month=2026-12'],
    ['//evil.example.com', '/'],
    ['https://evil.example.com', '/'],
    [undefined, '/'],
    [['/contas'], '/'],
  ])('maps %j to %s', (target, expected) => {
    expect(safeRedirect(target)).toBe(expected)
  })
})
