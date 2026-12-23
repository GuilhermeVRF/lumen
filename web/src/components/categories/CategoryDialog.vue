<script setup lang="ts">
import { reactive, watch } from 'vue'
import { toast } from 'vue-sonner'

import {
  type Category,
  type CategoryKind,
  useDeleteCategory,
  useSaveCategory,
} from '@/api/categories'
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { DEFAULT_CATEGORY_COLORS } from '@/lib/categories'

const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{ category: Category | null }>()

const save = useSaveCategory()
const remove = useDeleteCategory()

const PALETTE = [...new Set(Object.values(DEFAULT_CATEGORY_COLORS))]
const form = reactive({ name: '', color: PALETTE[0]!, kind: 'expense' as CategoryKind })

watch(open, (isOpen) => {
  if (!isOpen) return
  Object.assign(form, {
    name: props.category?.name ?? '',
    color: props.category?.color ?? PALETTE[0]!,
    kind: props.category?.kind ?? 'expense',
  })
})

function submit(): void {
  save.mutate(
    {
      id: props.category?.id,
      name: form.name.trim(),
      color: form.color.toUpperCase(),
      kind: form.kind,
    },
    {
      onSuccess: () => {
        toast.success(props.category ? 'Categoria atualizada' : 'Categoria criada')
        open.value = false
      },
      onError: (error) => toast.error(error.message),
    },
  )
}

function deleteCategory(): void {
  if (!props.category) return
  remove.mutate(props.category.id, {
    onSuccess: () => {
      toast.success('Categoria apagada')
      open.value = false
    },
    onError: (error) => toast.error(error.message),
  })
}
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent>
      <DialogHeader>
        <DialogTitle>{{ category ? 'Editar categoria' : 'Nova categoria' }}</DialogTitle>
        <DialogDescription v-if="category">
          Apagar a categoria deixa as transações dela sem categoria; as regras que apontam para ela
          também são apagadas.
        </DialogDescription>
      </DialogHeader>
      <form id="category-form" class="flex flex-col gap-4" @submit.prevent="submit">
        <div class="flex flex-col gap-1.5">
          <Label for="category-name">Nome</Label>
          <Input id="category-name" v-model="form.name" required maxlength="60" />
        </div>
        <div class="flex flex-col gap-1.5">
          <Label>Tipo</Label>
          <Select v-model="form.kind">
            <SelectTrigger class="w-full"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="expense">Despesa</SelectItem>
              <SelectItem value="income">Receita</SelectItem>
              <SelectItem value="transfer">Fora dos totais (transferência)</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <fieldset class="flex flex-col gap-2">
          <legend class="pb-1 text-sm font-medium">Cor</legend>
          <div class="flex flex-wrap items-center gap-2">
            <button
              v-for="color in PALETTE"
              :key="color"
              type="button"
              :aria-label="`Cor ${color}`"
              :aria-pressed="form.color.toUpperCase() === color"
              :class="[
                'size-8 cursor-pointer rounded-full ring-offset-2 ring-offset-[var(--card)]',
                form.color.toUpperCase() === color ? 'ring-foreground ring-2' : '',
              ]"
              :style="{ background: color }"
              @click="form.color = color"
            />
            <label class="text-subtle flex items-center gap-2 text-xs">
              outra
              <input v-model="form.color" type="color" class="size-8 cursor-pointer rounded" />
            </label>
          </div>
        </fieldset>
      </form>
      <DialogFooter class="sm:justify-between">
        <Button
          v-if="category"
          variant="destructive"
          :disabled="remove.isPending.value"
          @click="deleteCategory"
        >
          Apagar
        </Button>
        <div class="flex justify-end gap-2">
          <Button variant="ghost" @click="open = false">Cancelar</Button>
          <Button type="submit" form="category-form" :disabled="save.isPending.value"
            >Salvar</Button
          >
        </div>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
