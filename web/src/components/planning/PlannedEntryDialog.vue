<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import { toast } from 'vue-sonner'

import { useCategories } from '@/api/categories'
import {
  type Frequency,
  type PlannedEntry,
  useDeletePlannedEntry,
  useSavePlannedEntry,
} from '@/api/planning'
import type { Direction } from '@/api/transactions'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { formatShortDate, parseAmount } from '@/lib/format'
import { upcomingDates } from '@/lib/recurrence'

type Ending = 'never' | 'count' | 'until'

const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{ entry: PlannedEntry | null }>()

const { data: categories } = useCategories()
const save = useSavePlannedEntry()
const remove = useDeletePlannedEntry()

const FREQUENCIES: { value: Frequency; label: string }[] = [
  { value: 'once', label: 'Não repete' },
  { value: 'weekly', label: 'Semanal' },
  { value: 'monthly', label: 'Mensal' },
  { value: 'yearly', label: 'Anual' },
]

const today = () => new Date().toISOString().slice(0, 10)
const form = reactive({
  name: '',
  amount: '',
  direction: 'out' as Direction,
  categoryId: 'none',
  startDate: today(),
  frequency: 'monthly' as Frequency,
  interval: 1,
  ending: 'never' as Ending,
  count: 12,
  until: '',
})

watch(open, (isOpen) => {
  if (!isOpen) return
  const entry = props.entry
  Object.assign(form, {
    name: entry?.name ?? '',
    amount: entry ? entry.amount.replace('.', ',') : '',
    direction: entry?.direction ?? 'out',
    categoryId: entry?.category ? String(entry.category.id) : 'none',
    startDate: entry?.start_date ?? today(),
    frequency: entry?.frequency ?? 'monthly',
    interval: entry?.interval ?? 1,
    ending: entry?.count ? 'count' : entry?.until ? 'until' : 'never',
    count: entry?.count ?? 12,
    until: entry?.until ?? '',
  })
})

const schedule = computed(() => ({
  start: form.startDate,
  frequency: form.frequency,
  interval: Math.max(1, Number(form.interval) || 1),
  count: form.frequency !== 'once' && form.ending === 'count' ? Number(form.count) || 1 : null,
  until: form.frequency !== 'once' && form.ending === 'until' && form.until ? form.until : null,
}))

const preview = computed(() =>
  form.startDate ? upcomingDates(schedule.value, today(), 4).map(formatShortDate) : [],
)

function submit(): void {
  const amount = parseAmount(form.amount)
  if (amount === null || amount <= 0) {
    toast.error('Informe um valor maior que zero.')
    return
  }
  save.mutate(
    {
      id: props.entry?.id,
      name: form.name.trim(),
      amount: amount.toFixed(2),
      direction: form.direction,
      category_id: form.categoryId === 'none' ? null : Number(form.categoryId),
      start_date: form.startDate,
      ...schedule.value,
    },
    {
      onSuccess: () => {
        toast.success(props.entry ? 'Conta atualizada' : 'Conta planejada criada')
        open.value = false
      },
      onError: (error) => toast.error(error.message),
    },
  )
}

function deleteEntry(): void {
  if (!props.entry) return
  remove.mutate(props.entry.id, {
    onSuccess: () => {
      toast.success('Conta planejada apagada')
      open.value = false
    },
    onError: (error) => toast.error(error.message),
  })
}
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent class="sm:max-w-[520px]">
      <DialogHeader>
        <DialogTitle>{{ entry ? 'Editar conta planejada' : 'Nova conta planejada' }}</DialogTitle>
      </DialogHeader>
      <form id="planned-entry" class="grid grid-cols-2 gap-3" @submit.prevent="submit">
        <div class="col-span-2 flex flex-col gap-1.5">
          <Label for="planned-name">Nome</Label>
          <Input
            id="planned-name"
            v-model="form.name"
            required
            maxlength="120"
            placeholder="Internet"
          />
        </div>
        <div class="flex flex-col gap-1.5">
          <Label for="planned-amount">Valor (R$)</Label>
          <Input
            id="planned-amount"
            v-model="form.amount"
            inputmode="decimal"
            placeholder="0,00"
            class="tabular"
            required
          />
        </div>
        <div class="flex flex-col gap-1.5">
          <Label>Tipo</Label>
          <Select v-model="form.direction">
            <SelectTrigger class="w-full"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="out">Conta a pagar</SelectItem>
              <SelectItem value="in">Entrada esperada</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div class="flex flex-col gap-1.5">
          <Label>Categoria</Label>
          <Select v-model="form.categoryId">
            <SelectTrigger class="w-full"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="none">Sem categoria</SelectItem>
              <SelectItem
                v-for="category in categories"
                :key="category.id"
                :value="String(category.id)"
              >
                {{ category.name }}
              </SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div class="flex flex-col gap-1.5">
          <Label for="planned-start">{{
            form.frequency === 'once' ? 'Data' : 'Primeira data'
          }}</Label>
          <Input id="planned-start" v-model="form.startDate" type="date" required />
        </div>

        <fieldset class="col-span-2 flex flex-col gap-1.5">
          <legend class="pb-1.5 text-sm font-medium">Repetição</legend>
          <div class="bg-muted flex rounded-[10px] p-1" role="radiogroup">
            <button
              v-for="option in FREQUENCIES"
              :key="option.value"
              type="button"
              role="radio"
              :aria-checked="form.frequency === option.value"
              :class="[
                'h-9 flex-1 cursor-pointer rounded-lg text-[13px] font-semibold',
                form.frequency === option.value
                  ? 'bg-card text-foreground shadow-sm'
                  : 'text-muted-foreground',
              ]"
              @click="form.frequency = option.value"
            >
              {{ option.label }}
            </button>
          </div>
        </fieldset>

        <template v-if="form.frequency !== 'once'">
          <div class="flex flex-col gap-1.5">
            <Label for="planned-interval">A cada</Label>
            <Input
              id="planned-interval"
              v-model.number="form.interval"
              type="number"
              min="1"
              max="60"
            />
          </div>
          <div class="flex flex-col gap-1.5">
            <Label>Termina</Label>
            <Select v-model="form.ending">
              <SelectTrigger class="w-full"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="never">Nunca</SelectItem>
                <SelectItem value="count">Após N vezes</SelectItem>
                <SelectItem value="until">Em uma data</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div v-if="form.ending === 'count'" class="flex flex-col gap-1.5">
            <Label for="planned-count">Número de vezes</Label>
            <Input id="planned-count" v-model.number="form.count" type="number" min="1" max="600" />
          </div>
          <div v-if="form.ending === 'until'" class="flex flex-col gap-1.5">
            <Label for="planned-until">Última data</Label>
            <Input
              id="planned-until"
              v-model="form.until"
              type="date"
              :min="form.startDate"
              required
            />
          </div>
        </template>

        <p class="bg-muted text-muted-foreground col-span-2 rounded-[10px] px-3 py-2.5 text-[13px]">
          Próximas:
          <span class="text-foreground tabular font-medium">
            {{ preview.length ? preview.join(', ') : 'nenhuma — a série já terminou' }}
          </span>
        </p>
      </form>
      <DialogFooter class="sm:justify-between">
        <Button
          v-if="entry"
          variant="destructive"
          :disabled="remove.isPending.value"
          @click="deleteEntry"
        >
          Apagar
        </Button>
        <div class="flex justify-end gap-2">
          <Button variant="ghost" @click="open = false">Cancelar</Button>
          <Button type="submit" form="planned-entry" :disabled="save.isPending.value"
            >Salvar</Button
          >
        </div>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
