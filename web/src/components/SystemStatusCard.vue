<script setup lang="ts">
import { computed } from 'vue'

import { useHealth } from '@/api/health'
import LumenLogo from '@/components/brand/LumenLogo.vue'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'

const { data, isPending, isError } = useHealth()

const apiLabel = computed(() => {
  if (isPending.value) return 'Verificando…'
  if (isError.value) return 'Fora do ar'
  return data.value?.status === 'ok' ? 'No ar' : 'Com problemas'
})

const databaseLabel = computed(() => {
  if (isPending.value) return 'Verificando…'
  return data.value?.database === 'ok' ? 'Conectado' : 'Indisponível'
})

const apiHealthy = computed(() => data.value?.status === 'ok')
</script>

<template>
  <main class="mx-auto flex min-h-svh max-w-xl flex-col justify-center gap-8 px-4 py-12">
    <LumenLogo :size="40" />
    <Card>
      <CardHeader>
        <CardTitle class="font-heading text-xl">Base do Lumen</CardTitle>
        <CardDescription>
          Fase 1: front e API conversando. As telas chegam nas próximas fases.
        </CardDescription>
      </CardHeader>
      <CardContent class="flex flex-col gap-3 text-sm">
        <div class="flex items-center justify-between">
          <span class="text-muted-foreground">API</span>
          <Badge
            :class="
              apiHealthy ? 'bg-income-soft text-income-ink' : 'bg-expense-soft text-expense-ink'
            "
          >
            {{ apiLabel }}
          </Badge>
        </div>
        <div class="flex items-center justify-between">
          <span class="text-muted-foreground">Banco de dados</span>
          <Badge
            :class="
              data?.database === 'ok'
                ? 'bg-income-soft text-income-ink'
                : 'bg-expense-soft text-expense-ink'
            "
          >
            {{ databaseLabel }}
          </Badge>
        </div>
      </CardContent>
    </Card>
  </main>
</template>
