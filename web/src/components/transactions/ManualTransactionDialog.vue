<script setup lang="ts">
import { reactive, watch } from 'vue'
import { toast } from 'vue-sonner'

import { useCategories } from '@/api/categories'
import { type Direction, useCreateTransaction } from '@/api/transactions'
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
import { parseAmount } from '@/lib/format'

const open = defineModel<boolean>('open', { required: true })

const { data: categories } = useCategories()
const create = useCreateTransaction()

const today = () => new Date().toISOString().slice(0, 10)
const form = reactive({
  date: today(),
  description: '',
  amount: '',
  direction: 'out' as Direction,
  categoryId: 'auto',
})

watch(open, (isOpen) => {
  if (isOpen)
    Object.assign(form, { date: today(), description: '', amount: '', categoryId: 'auto' })
})

function submit(): void {
  const amount = parseAmount(form.amount)
  if (amount === null || amount <= 0) {
    toast.error('Informe um valor maior que zero.')
    return
  }
  create.mutate(
    {
      date: form.date,
      description: form.description.trim(),
      amount: amount.toFixed(2),
      direction: form.direction,
      category_id: form.categoryId === 'auto' ? null : Number(form.categoryId),
    },
    {
      onSuccess: () => {
        toast.success('Lançamento criado')
        open.value = false
      },
      onError: (error) => toast.error(error.message),
    },
  )
}
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent>
      <DialogHeader>
        <DialogTitle>Lançamento manual</DialogTitle>
      </DialogHeader>
      <form id="manual-transaction" class="grid grid-cols-2 gap-3" @submit.prevent="submit">
        <div class="col-span-2 flex flex-col gap-1.5">
          <Label for="manual-description">Descrição</Label>
          <Input id="manual-description" v-model="form.description" required maxlength="255" />
        </div>
        <div class="flex flex-col gap-1.5">
          <Label for="manual-amount">Valor (R$)</Label>
          <Input
            id="manual-amount"
            v-model="form.amount"
            inputmode="decimal"
            placeholder="0,00"
            class="tabular"
            required
          />
        </div>
        <div class="flex flex-col gap-1.5">
          <Label for="manual-date">Data</Label>
          <Input id="manual-date" v-model="form.date" type="date" required />
        </div>
        <div class="flex flex-col gap-1.5">
          <Label>Tipo</Label>
          <Select v-model="form.direction">
            <SelectTrigger class="w-full"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="out">Saída</SelectItem>
              <SelectItem value="in">Entrada</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div class="flex flex-col gap-1.5">
          <Label>Categoria</Label>
          <Select v-model="form.categoryId">
            <SelectTrigger class="w-full"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="auto">Automática (regras)</SelectItem>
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
      </form>
      <DialogFooter>
        <Button variant="ghost" @click="open = false">Cancelar</Button>
        <Button type="submit" form="manual-transaction" :disabled="create.isPending.value">
          Salvar
        </Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
