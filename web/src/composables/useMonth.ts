import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { formatMonth } from '@/lib/format'
import { currentMonthKey, isMonthKey, shiftMonth } from '@/lib/month'

/** The month a screen shows, kept in the URL (`?month=2026-12`) so reloads keep it. */
export function useMonth() {
  const route = useRoute()
  const router = useRouter()

  const month = computed(() =>
    isMonthKey(route.query.month) ? route.query.month : currentMonthKey(),
  )
  const label = computed(() => formatMonth(month.value))
  const isCurrent = computed(() => month.value === currentMonthKey())

  function go(delta: number): void {
    void router.replace({ query: { ...route.query, month: shiftMonth(month.value, delta) } })
  }

  return { month, label, isCurrent, previous: () => go(-1), next: () => go(1) }
}
