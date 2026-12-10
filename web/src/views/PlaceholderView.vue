<script setup lang="ts">
import { Inbox } from '@lucide/vue'
import { useRoute } from 'vue-router'

import EmptyState from '@/components/lumen/EmptyState.vue'
import PageHeader from '@/layout/PageHeader.vue'

const route = useRoute()
</script>

<template>
  <PageHeader :title="route.meta.title ?? ''" />
  <section class="bg-card rounded-lg border">
    <EmptyState
      title="Em construção"
      description="Esta tela segue o protótipo aprovado e chega nas próximas fases."
    >
      <template #icon><Inbox /></template>
    </EmptyState>
  </section>
</template>
