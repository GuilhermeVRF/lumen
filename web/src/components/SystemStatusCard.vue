<script setup lang="ts">
import { computed } from 'vue'

import { useHealth } from '@/api/health'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'

const { data, isPending, isError } = useHealth()

const api = computed(() => {
  if (isPending.value) return { label: 'Verificando…', variant: 'default' } as const
  if (isError.value) return { label: 'Fora do ar', variant: 'expense' } as const
  return data.value?.status === 'ok'
    ? ({ label: 'No ar', variant: 'income' } as const)
    : ({ label: 'Com problemas', variant: 'warning' } as const)
})

const database = computed(() => {
  if (isPending.value) return { label: 'Verificando…', variant: 'default' } as const
  return data.value?.database === 'ok'
    ? ({ label: 'Conectado', variant: 'income' } as const)
    : ({ label: 'Indisponível', variant: 'expense' } as const)
})
</script>

<template>
  <Card>
    <CardHeader>
      <CardTitle class="text-base">Estado do sistema</CardTitle>
      <CardDescription>API e banco de dados do Lumen.</CardDescription>
    </CardHeader>
    <CardContent class="flex flex-col gap-3 text-sm">
      <div class="flex items-center justify-between">
        <span class="text-muted-foreground">API</span>
        <Badge :variant="api.variant">{{ api.label }}</Badge>
      </div>
      <div class="flex items-center justify-between">
        <span class="text-muted-foreground">Banco de dados</span>
        <Badge :variant="database.variant">{{ database.label }}</Badge>
      </div>
    </CardContent>
  </Card>
</template>
