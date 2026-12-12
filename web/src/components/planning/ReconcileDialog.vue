<script setup lang="ts">
import { ref, watch } from 'vue'
import { toast } from 'vue-sonner'

import { type Occurrence, useMarkPaid } from '@/api/planning'
import MoneyAmount from '@/components/lumen/MoneyAmount.vue'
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
import { formatShortDate, formatVariation } from '@/lib/format'

const props = defineProps<{ occurrence: Occurrence | null }>()
const emit = defineEmits<{ close: [] }>()

const MANUAL = 'manual'
const choice = ref<number | typeof MANUAL>(MANUAL)
const markPaid = useMarkPaid()

watch(
  () => props.occurrence,
  (occurrence) => {
    choice.value = occurrence?.suggestions[0]?.id ?? MANUAL
  },
)

/** "mesmo valor" or "+2,1% de diferença", relative to the planned amount. */
function difference(amount: string): string {
  const planned = Number(props.occurrence?.amount ?? 0)
  const ratio = planned ? (Number(amount) - planned) / planned : 0
  return Math.abs(ratio) < 0.0005 ? 'mesmo valor' : `${formatVariation(ratio)} de diferença`
}

function confirm(): void {
  const occurrence = props.occurrence
  if (!occurrence) return
  markPaid.mutate(
    {
      entryId: occurrence.entry_id,
      date: occurrence.date,
      transactionId: choice.value === MANUAL ? null : choice.value,
    },
    {
      onSuccess: () => {
        toast.success(`${occurrence.name} marcada como paga`)
        emit('close')
      },
      onError: (error) => toast.error(error.message),
    },
  )
}
</script>

<template>
  <Dialog :open="occurrence !== null" @update:open="(open) => !open && emit('close')">
    <DialogContent v-if="occurrence" class="sm:max-w-[520px]">
      <DialogHeader>
        <DialogTitle>Conciliar “{{ occurrence.name }}”</DialogTitle>
        <DialogDescription>
          Vencimento em {{ formatShortDate(occurrence.date) }}. Escolha a transação que pagou esta
          conta.
        </DialogDescription>
      </DialogHeader>

      <div class="flex flex-col gap-2" role="radiogroup" aria-label="Pagamento">
        <button
          v-for="suggestion in occurrence.suggestions"
          :key="suggestion.id"
          type="button"
          role="radio"
          :aria-checked="choice === suggestion.id"
          :class="[
            'flex cursor-pointer items-center gap-3 rounded-lg border p-3.5 text-left',
            choice === suggestion.id ? 'border-primary bg-accent' : 'bg-card hover:bg-muted',
          ]"
          @click="choice = suggestion.id"
        >
          <span class="flex min-w-0 flex-1 flex-col gap-0.5">
            <span class="truncate text-sm font-medium">{{ suggestion.description }}</span>
            <span class="text-subtle text-xs">
              {{ formatShortDate(suggestion.date) }}
              <template v-if="suggestion.account_name"> · {{ suggestion.account_name }}</template>
            </span>
          </span>
          <span class="flex flex-col items-end gap-1">
            <MoneyAmount :amount="Number(suggestion.amount)" class="text-sm font-semibold" />
            <Badge
              :variant="difference(suggestion.amount) === 'mesmo valor' ? 'income' : 'warning'"
            >
              {{ difference(suggestion.amount) }}
            </Badge>
          </span>
        </button>
        <button
          type="button"
          role="radio"
          :aria-checked="choice === MANUAL"
          :class="[
            'flex cursor-pointer flex-col gap-0.5 rounded-lg border border-dashed p-3.5 text-left',
            choice === MANUAL ? 'border-primary bg-accent' : 'hover:bg-muted',
          ]"
          @click="choice = MANUAL"
        >
          <span class="text-sm font-medium">Marcar como paga sem transação</span>
          <span class="text-subtle text-xs">
            {{
              occurrence.suggestions.length
                ? 'Use se nenhuma das sugestões for o pagamento.'
                : 'Nenhuma transação parecida apareceu (até 5% de diferença e 5 dias).'
            }}
          </span>
        </button>
      </div>

      <DialogFooter>
        <Button variant="ghost" @click="emit('close')">Cancelar</Button>
        <Button :disabled="markPaid.isPending.value" @click="confirm">Confirmar pagamento</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
