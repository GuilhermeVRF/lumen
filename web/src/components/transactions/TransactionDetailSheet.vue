<script setup lang="ts">
import { Link2, Sparkles, Trash2 } from '@lucide/vue'
import { ref, watch } from 'vue'
import { toast } from 'vue-sonner'

import { type Category, useCategories } from '@/api/categories'
import { previewRule, type RulePreview, useSaveRule } from '@/api/rules'
import { type Transaction, useDeleteTransaction, useUpdateTransaction } from '@/api/transactions'
import MoneyAmount from '@/components/lumen/MoneyAmount.vue'
import CategoryPicker from '@/components/transactions/CategoryPicker.vue'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from '@/components/ui/sheet'
import { Switch } from '@/components/ui/switch'
import { formatDateTime } from '@/lib/format'
import { pluralize } from '@/lib/text'

const props = defineProps<{ transaction: Transaction | null }>()
const emit = defineEmits<{ close: [] }>()

const { data: categories } = useCategories()
const update = useUpdateTransaction()
const remove = useDeleteTransaction()
const saveRule = useSaveRule()

const notes = ref('')
const rule = ref<{ pattern: string; category: Category; preview: RulePreview | null } | null>(null)

watch(
  () => props.transaction?.id,
  () => {
    notes.value = props.transaction?.notes ?? ''
    rule.value = null
  },
  { immediate: true },
)

const SOURCE_LABELS = {
  user: 'escolhida por você',
  rule: 'por uma regra',
  mapping: 'pela categoria do banco',
  transfer: 'transferência detectada',
} as const

function patch(changes: Parameters<typeof update.mutate>[0]['patch'], success?: string): void {
  const transaction = props.transaction
  if (!transaction) return
  update.mutate(
    { id: transaction.id, patch: changes },
    {
      onSuccess: () => success && toast.success(success),
      onError: (error) => toast.error(error.message),
    },
  )
}

async function pickCategory(categoryId: number | null): Promise<void> {
  const transaction = props.transaction
  if (!transaction || transaction.category?.id === categoryId) return
  patch({ category_id: categoryId })
  const category = categories.value?.find((item) => item.id === categoryId)
  if (!category) {
    rule.value = null
    return
  }
  const pattern = transaction.merchant_name ?? transaction.description
  rule.value = { pattern, category, preview: null }
  try {
    rule.value.preview = await previewRule(
      transaction.merchant_name ? 'merchant' : 'description',
      'contains',
      pattern,
    )
  } catch {
    // The preview only adds a count to the suggestion; the rule can be created without it.
  }
}

function createRule(): void {
  const transaction = props.transaction
  if (!rule.value || !transaction) return
  saveRule.mutate(
    {
      field: transaction.merchant_name ? 'merchant' : 'description',
      operator: 'contains',
      pattern: rule.value.pattern.trim(),
      category_id: rule.value.category.id,
      mark_as_transfer: false,
    },
    {
      onSuccess: (result) => {
        toast.success('Regra criada', {
          description: `${pluralize(result.recategorized, 'transação recategorizada', 'transações recategorizadas')}.`,
        })
        rule.value = null
      },
      onError: (error) => toast.error(error.message),
    },
  )
}

function saveNotes(): void {
  const value = notes.value.trim() || null
  if (value !== (props.transaction?.notes ?? null)) patch({ notes: value }, 'Observação salva')
}

function deleteManual(): void {
  const transaction = props.transaction
  if (!transaction) return
  remove.mutate(transaction.id, {
    onSuccess: () => {
      toast.success('Lançamento apagado')
      emit('close')
    },
    onError: (error) => toast.error(error.message),
  })
}
</script>

<template>
  <Sheet :open="transaction !== null" @update:open="(open) => !open && emit('close')">
    <SheetContent class="w-full gap-0 overflow-y-auto sm:max-w-[420px]">
      <template v-if="transaction">
        <SheetHeader class="gap-1.5 border-b pb-5">
          <SheetDescription class="text-xs font-semibold">Detalhes</SheetDescription>
          <SheetTitle class="text-lg">{{ transaction.description }}</SheetTitle>
          <MoneyAmount
            :amount="Number(transaction.amount)"
            :direction="transaction.direction"
            :muted="transaction.is_transfer"
            class="font-heading text-[32px] font-semibold tracking-[-0.02em]"
          />
          <div class="flex flex-wrap gap-2">
            <Badge v-if="transaction.status === 'pending'" variant="warning">Pendente</Badge>
            <Badge v-if="transaction.is_transfer">Fora dos totais</Badge>
            <Badge v-if="transaction.source === 'manual'">Manual</Badge>
          </div>
        </SheetHeader>

        <div class="flex flex-col gap-6 p-4">
          <dl class="grid grid-cols-[120px_minmax(0,1fr)] gap-x-3 gap-y-2.5 text-sm">
            <dt class="text-subtle">Data</dt>
            <dd>{{ formatDateTime(transaction.date) }}</dd>
            <template v-if="transaction.account">
              <dt class="text-subtle">Conta</dt>
              <dd>{{ transaction.account.name }}</dd>
            </template>
            <dt class="text-subtle">Origem</dt>
            <dd>
              {{ transaction.source === 'pluggy' ? 'Open Finance · Pluggy' : 'Lançamento manual' }}
            </dd>
            <template v-if="transaction.merchant_name">
              <dt class="text-subtle">Estabelecimento</dt>
              <dd>{{ transaction.merchant_name }}</dd>
            </template>
          </dl>

          <section class="flex flex-col gap-2.5">
            <div class="flex items-baseline justify-between gap-2">
              <h3 class="text-sm font-semibold">Categoria</h3>
              <span v-if="transaction.category_source" class="text-subtle text-xs">
                {{ SOURCE_LABELS[transaction.category_source] }}
              </span>
            </div>
            <CategoryPicker
              :categories="categories ?? []"
              :selected-id="transaction.category?.id ?? null"
              @pick="pickCategory"
            />
          </section>

          <section
            v-if="rule"
            class="border-primary bg-accent flex flex-col gap-3 rounded-lg border border-dashed p-4"
          >
            <span class="flex items-center gap-2 text-sm font-semibold">
              <Sparkles class="text-primary-text size-4" aria-hidden="true" />
              Criar uma regra?
            </span>
            <p class="text-muted-foreground text-sm leading-relaxed">
              Sempre categorizar
              {{ transaction.merchant_name ? 'estabelecimentos' : 'descrições' }} que contenham o
              texto abaixo como <strong class="text-foreground">{{ rule.category.name }}</strong>.
              <template v-if="rule.preview">
                Vale também para
                {{
                  pluralize(
                    rule.preview.match_count,
                    'transação já importada',
                    'transações já importadas',
                  )
                }}.
              </template>
            </p>
            <Label for="rule-pattern" class="sr-only">Texto da regra</Label>
            <Input id="rule-pattern" v-model="rule.pattern" class="h-9 bg-card" />
            <div class="flex gap-2">
              <Button size="sm" :disabled="saveRule.isPending.value" @click="createRule">
                Criar regra
              </Button>
              <Button size="sm" variant="ghost" @click="rule = null">Só esta vez</Button>
            </div>
          </section>

          <section class="flex items-center justify-between gap-4 border-t pt-4">
            <Label for="transfer-switch" class="flex flex-col items-start gap-0.5">
              <span class="text-sm font-medium">Fora dos totais</span>
              <span class="text-subtle text-xs font-normal">
                Transferência entre contas suas ou pagamento de fatura
              </span>
            </Label>
            <Switch
              id="transfer-switch"
              :model-value="transaction.is_transfer"
              @update:model-value="(value) => patch({ is_transfer: Boolean(value) })"
            />
          </section>

          <section class="flex flex-col gap-1.5">
            <Label for="transaction-notes">Observação</Label>
            <textarea
              id="transaction-notes"
              v-model="notes"
              rows="2"
              class="bg-card focus-visible:ring-ring/50 rounded-lg border px-3 py-2 text-sm outline-none focus-visible:ring-3"
              placeholder="Ex.: jantar de aniversário"
              @blur="saveNotes"
            />
          </section>

          <RouterLink
            :to="{ name: 'planning' }"
            class="text-primary-text flex items-center gap-2 text-sm font-semibold hover:underline"
          >
            <Link2 class="size-4" aria-hidden="true" />
            Vincular a uma conta planejada
          </RouterLink>

          <Button
            v-if="transaction.source === 'manual'"
            variant="destructive"
            class="self-start"
            :disabled="remove.isPending.value"
            @click="deleteManual"
          >
            <Trash2 />
            Apagar lançamento
          </Button>
        </div>
      </template>
    </SheetContent>
  </Sheet>
</template>
