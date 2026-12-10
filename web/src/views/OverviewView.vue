<script setup lang="ts">
import { Inbox } from '@lucide/vue'

import EmptyState from '@/components/lumen/EmptyState.vue'
import SystemStatusCard from '@/components/SystemStatusCard.vue'
import PageHeader from '@/layout/PageHeader.vue'
</script>

<template>
  <PageHeader title="Visão geral" />
  <div class="grid gap-4 lg:grid-cols-[2fr_1fr]">
    <section class="bg-card rounded-lg border">
      <EmptyState
        title="Em construção"
        description="Saldo, fluxo do mês e orçamento aparecem aqui depois da integração com a Pluggy."
      >
        <template #icon><Inbox /></template>
      </EmptyState>
    </section>
    <SystemStatusCard />
  </div>
</template>
