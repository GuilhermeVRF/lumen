<script setup lang="ts">
import { computed } from 'vue'

import type { OccurrenceStatus } from '@/api/dashboard'
import { Badge, type BadgeVariants } from '@/components/ui/badge'

const props = defineProps<{ status: OccurrenceStatus; date?: string }>()

const STATUS: Record<OccurrenceStatus, { label: string; variant: BadgeVariants['variant'] }> = {
  paid: { label: 'Pago', variant: 'income' },
  suggested: { label: 'Sugestão', variant: 'warning' },
  late: { label: 'Atrasado', variant: 'expense' },
  open: { label: 'Previsto', variant: 'default' },
}

const badge = computed(() => STATUS[props.status])
</script>

<template>
  <Badge :variant="badge.variant">{{ badge.label }}</Badge>
</template>
