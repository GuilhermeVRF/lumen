<script setup lang="ts">
import { Landmark, RefreshCw, ShieldCheck } from '@lucide/vue'
import { computed, ref } from 'vue'
import { toast } from 'vue-sonner'

import {
  type Account,
  type BankConnection,
  needsReconnect,
  useBankConnections,
  useDeleteConnection,
  useRegisterConnection,
  useSyncConnection,
} from '@/api/pluggy'
import AlertBanner from '@/components/lumen/AlertBanner.vue'
import EmptyState from '@/components/lumen/EmptyState.vue'
import KpiCard from '@/components/lumen/KpiCard.vue'
import MoneyAmount from '@/components/lumen/MoneyAmount.vue'
import ConnectBankButton from '@/components/pluggy/ConnectBankButton.vue'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import PageHeader from '@/layout/PageHeader.vue'
import { formatCurrency, formatDateTime } from '@/lib/format'

const { data: connections, isPending, isError, error } = useBankConnections()
const sync = useSyncConnection()
const remove = useDeleteConnection()
const register = useRegisterConnection()

const pendingDelete = ref<BankConnection | null>(null)
const meuPluggyItemId = ref('')

const totals = computed(() => {
  const accounts = (connections.value ?? []).flatMap((connection) => connection.accounts)
  const sum = (type: 'BANK' | 'CREDIT') =>
    accounts
      .filter((account) => account.type === type)
      .reduce((total, account) => total + Number(account.balance), 0)
  const available = accounts
    .filter((account) => account.type === 'CREDIT' && account.available_credit_limit !== null)
    .reduce((total, account) => total + Number(account.available_credit_limit), 0)
  return { bank: sum('BANK'), cards: sum('CREDIT'), available }
})

/** Share of the card limit in use, for the usage bar (null when the bank omits the limit). */
function cardUsage(account: Account): number | null {
  if (account.type !== 'CREDIT' || !account.credit_limit || !Number(account.credit_limit))
    return null
  const limit = Number(account.credit_limit)
  const used =
    account.available_credit_limit !== null
      ? limit - Number(account.available_credit_limit)
      : Number(account.balance)
  return Math.min(Math.max(used / limit, 0), 1)
}

function statusBadge(connection: BankConnection) {
  if (needsReconnect(connection))
    return { label: 'Precisa reconectar', variant: 'expense' } as const
  if (connection.status === 'UPDATING') return { label: 'Atualizando', variant: 'info' } as const
  if (connection.status === 'DELETED')
    return { label: 'Removida na Pluggy', variant: 'default' } as const
  return { label: 'Conectado', variant: 'income' } as const
}

function syncNow(connection: BankConnection): void {
  sync.mutate(connection.id, {
    onSuccess: (result) =>
      toast.success(`${connection.connector_name} sincronizado`, {
        description: `${result.created} novas, ${result.updated} atualizadas.`,
      }),
    onError: (failure) => toast.error(failure.message),
  })
}

function confirmDelete(): void {
  const connection = pendingDelete.value
  if (!connection) return
  remove.mutate(connection.id, {
    onSuccess: () => toast.success(`${connection.connector_name} desconectado`),
    onError: (failure) => toast.error(failure.message),
    onSettled: () => (pendingDelete.value = null),
  })
}

function linkMeuPluggy(): void {
  const itemId = meuPluggyItemId.value.trim()
  if (!itemId) return
  register.mutate(itemId, {
    onSuccess: (result) => {
      meuPluggyItemId.value = ''
      toast.success(`${result.item.connector_name} vinculado`, {
        description: `${result.created} transações importadas.`,
      })
    },
    onError: (failure) => toast.error(failure.message),
  })
}
</script>

<template>
  <PageHeader title="Contas">
    <template #actions>
      <ConnectBankButton />
    </template>
  </PageHeader>

  <AlertBanner v-if="isError" tone="error">{{ error?.message }}</AlertBanner>

  <div v-if="connections?.length" class="grid grid-cols-[repeat(auto-fit,minmax(220px,1fr))] gap-4">
    <KpiCard label="Saldo em contas"><MoneyAmount :amount="totals.bank" /></KpiCard>
    <KpiCard label="Faturas abertas"><MoneyAmount :amount="totals.cards" /></KpiCard>
    <KpiCard v-if="totals.available" label="Limite disponível">
      <MoneyAmount :amount="totals.available" />
    </KpiCard>
  </div>

  <div v-if="isPending" class="flex flex-col gap-4">
    <Skeleton v-for="index in 2" :key="index" class="h-40 rounded-lg" />
  </div>

  <section v-else-if="!connections?.length" class="bg-card rounded-lg border">
    <EmptyState
      title="Nenhum banco conectado"
      description="Conecte sua conta pelo Open Finance e as transações aparecem aqui sozinhas."
    >
      <template #icon><Landmark /></template>
      <ConnectBankButton size="sm" />
    </EmptyState>
  </section>

  <section
    v-for="connection in connections"
    :key="connection.id"
    class="bg-card overflow-hidden rounded-lg border"
  >
    <div class="flex flex-wrap items-center gap-3.5 border-b px-5 py-4">
      <img
        v-if="connection.connector_image_url"
        :src="connection.connector_image_url"
        alt=""
        class="size-11 shrink-0 rounded-xl border object-contain p-1"
      />
      <span
        v-else
        class="bg-muted flex size-11 shrink-0 items-center justify-center rounded-xl text-sm font-bold"
        aria-hidden="true"
      >
        {{ connection.connector_name.slice(0, 2).toUpperCase() }}
      </span>
      <div class="flex min-w-44 flex-1 flex-col gap-1">
        <span class="flex flex-wrap items-center gap-2.5 text-base font-semibold">
          {{ connection.connector_name }}
          <Badge :variant="statusBadge(connection).variant">{{
            statusBadge(connection).label
          }}</Badge>
        </span>
        <span class="text-subtle text-[13px]">
          <template v-if="connection.last_synced_at">
            Sincronizado em {{ formatDateTime(connection.last_synced_at) }}
          </template>
          <template v-if="connection.consent_expires_at">
            · consentimento até {{ formatDateTime(connection.consent_expires_at, false) }}
          </template>
        </span>
      </div>
      <ConnectBankButton
        v-if="needsReconnect(connection)"
        :item-id="connection.id"
        :pluggy-item-id="connection.pluggy_item_id"
        size="sm"
      />
      <Button
        v-else
        variant="outline"
        size="sm"
        :disabled="sync.isPending.value"
        @click="syncNow(connection)"
      >
        <RefreshCw />
        Sincronizar
      </Button>
      <Button variant="destructive" size="sm" @click="pendingDelete = connection">
        Desconectar
      </Button>
    </div>
    <p
      v-if="needsReconnect(connection)"
      class="bg-expense-soft text-expense-ink px-5 py-3 text-[13px] leading-relaxed"
    >
      O banco pediu uma nova autorização
      <template v-if="connection.error_code">({{ connection.error_code }})</template>. Os dados
      ficam congelados até você reconectar; o histórico é mantido.
    </p>
    <div
      v-for="account in connection.accounts"
      :key="account.id"
      class="flex flex-wrap items-center gap-3.5 border-t px-5 py-3.5 first:border-t-0"
    >
      <span class="flex min-w-44 flex-1 flex-col gap-0.5">
        <span class="text-sm font-medium">{{ account.name }}</span>
        <span class="text-subtle text-xs">
          {{ account.type === 'CREDIT' ? `Cartão final ${account.number ?? '—'}` : account.number }}
          <template v-if="account.balance_due_date">
            · vence {{ formatDateTime(account.balance_due_date, false) }}
          </template>
        </span>
      </span>
      <span v-if="cardUsage(account) !== null" class="flex w-44 flex-col gap-1.5">
        <span class="bg-muted h-1.5 overflow-hidden rounded-full">
          <span
            class="bg-primary block h-full rounded-full"
            :style="{ width: `${cardUsage(account)! * 100}%` }"
          />
        </span>
        <span class="text-subtle tabular text-xs">
          {{ Math.round(cardUsage(account)! * 100) }}% do limite de
          {{ formatCurrency(Number(account.credit_limit)) }}
        </span>
      </span>
      <span class="flex w-36 flex-col items-end gap-0.5">
        <MoneyAmount :amount="Number(account.balance)" class="text-base font-semibold" />
        <span class="text-subtle text-xs">
          {{ account.type === 'CREDIT' ? 'fatura aberta' : 'saldo' }}
        </span>
      </span>
    </div>
  </section>

  <section class="bg-card flex flex-col gap-4 rounded-lg border p-5">
    <div class="flex flex-col gap-1">
      <h2 class="text-base font-semibold">Usar o Meu Pluggy (uso pessoal, gratuito)</h2>
      <p class="text-muted-foreground text-sm leading-relaxed">
        Conecte seus bancos no meu.pluggy.ai, adicione o conector MeuPluggy no Dashboard da Pluggy e
        cole aqui o ID da conexão (itemId).
      </p>
    </div>
    <form class="flex flex-wrap items-end gap-3" @submit.prevent="linkMeuPluggy">
      <div class="flex min-w-64 flex-1 flex-col gap-1.5">
        <Label for="meu-pluggy-item">ID da conexão (itemId)</Label>
        <Input
          id="meu-pluggy-item"
          v-model="meuPluggyItemId"
          placeholder="a5c763cb-0952-457b-9936-630f79c5b016"
          class="font-mono text-[13px]"
        />
      </div>
      <Button
        type="submit"
        variant="outline"
        :disabled="register.isPending.value || !meuPluggyItemId.trim()"
      >
        {{ register.isPending.value ? 'Importando…' : 'Vincular' }}
      </Button>
    </form>
  </section>

  <p class="text-muted-foreground flex items-start gap-2.5 text-[13px] leading-relaxed">
    <ShieldCheck class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
    Conexões via Open Finance pela Pluggy. O Lumen guarda só o identificador da conexão, nunca a
    senha do banco. Novas transações chegam por webhook e há uma checagem diária de reserva.
  </p>

  <Dialog :open="pendingDelete !== null" @update:open="(open) => !open && (pendingDelete = null)">
    <DialogContent>
      <DialogHeader>
        <DialogTitle>Desconectar {{ pendingDelete?.connector_name }}?</DialogTitle>
        <DialogDescription>
          A conexão é revogada na Pluggy e as contas e transações importadas dela são apagadas do
          Lumen. Lançamentos manuais continuam.
        </DialogDescription>
      </DialogHeader>
      <DialogFooter>
        <Button variant="ghost" @click="pendingDelete = null">Cancelar</Button>
        <Button variant="destructive" :disabled="remove.isPending.value" @click="confirmDelete">
          Desconectar
        </Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
