<script setup lang="ts">
import { refDebounced } from '@vueuse/core'
import { computed, reactive, ref, watch } from 'vue'
import { toast } from 'vue-sonner'

import { useCategories } from '@/api/categories'
import {
  previewRule,
  type Rule,
  RULE_FIELD_LABELS,
  RULE_OPERATOR_LABELS,
  type RuleField,
  type RuleOperator,
  type RulePreview,
  useDeleteRule,
  useSaveRule,
} from '@/api/rules'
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
import { Switch } from '@/components/ui/switch'
import { pluralize } from '@/lib/text'

const open = defineModel<boolean>('open', { required: true })
const props = defineProps<{ rule: Rule | null }>()

const { data: categories } = useCategories()
const save = useSaveRule()
const remove = useDeleteRule()

const form = reactive({
  field: 'description' as RuleField,
  operator: 'contains' as RuleOperator,
  pattern: '',
  categoryId: '',
  markAsTransfer: false,
})
const preview = ref<RulePreview | null>(null)

watch(open, (isOpen) => {
  if (!isOpen) return
  Object.assign(form, {
    field: props.rule?.field ?? 'description',
    operator: props.rule?.operator ?? 'contains',
    pattern: props.rule?.pattern ?? '',
    categoryId: props.rule ? String(props.rule.category.id) : '',
    markAsTransfer: props.rule?.mark_as_transfer ?? false,
  })
})

const condition = computed(() => ({ ...form }))
const debouncedCondition = refDebounced(condition, 350)

watch(debouncedCondition, async ({ field, operator, pattern }) => {
  if (pattern.trim().length < 2) {
    preview.value = null
    return
  }
  try {
    preview.value = await previewRule(field, operator, pattern.trim())
  } catch {
    // The preview is a hint; saving still validates the rule.
    preview.value = null
  }
})

function submit(): void {
  if (!form.categoryId) {
    toast.error('Escolha a categoria da regra.')
    return
  }
  save.mutate(
    {
      id: props.rule?.id,
      field: form.field,
      operator: form.operator,
      pattern: form.pattern.trim(),
      category_id: Number(form.categoryId),
      mark_as_transfer: form.markAsTransfer,
    },
    {
      onSuccess: (result) => {
        toast.success(props.rule ? 'Regra atualizada' : 'Regra criada', {
          description: `${pluralize(result.recategorized, 'transação recategorizada', 'transações recategorizadas')}.`,
        })
        open.value = false
      },
      onError: (error) => toast.error(error.message),
    },
  )
}

function deleteRule(): void {
  if (!props.rule) return
  remove.mutate(props.rule.id, {
    onSuccess: () => {
      toast.success('Regra apagada')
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
        <DialogTitle>{{ rule ? 'Editar regra' : 'Nova regra' }}</DialogTitle>
      </DialogHeader>
      <form id="rule-form" class="grid grid-cols-2 gap-3" @submit.prevent="submit">
        <div class="flex flex-col gap-1.5">
          <Label>Quando</Label>
          <Select v-model="form.field">
            <SelectTrigger class="w-full"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem v-for="(label, value) in RULE_FIELD_LABELS" :key="value" :value="value">
                {{ label }}
              </SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div class="flex flex-col gap-1.5">
          <Label>Condição</Label>
          <Select v-model="form.operator">
            <SelectTrigger class="w-full"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem
                v-for="(label, value) in RULE_OPERATOR_LABELS"
                :key="value"
                :value="value"
              >
                {{ label }}
              </SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div class="col-span-2 flex flex-col gap-1.5">
          <Label for="rule-pattern-input">Texto</Label>
          <Input
            id="rule-pattern-input"
            v-model="form.pattern"
            required
            minlength="2"
            maxlength="120"
            placeholder="uber"
          />
          <span class="text-subtle text-xs">Maiúsculas e acentos são ignorados.</span>
        </div>
        <div class="col-span-2 flex flex-col gap-1.5">
          <Label>Então categoria</Label>
          <Select v-model="form.categoryId">
            <SelectTrigger class="w-full"
              ><SelectValue placeholder="Escolha a categoria"
            /></SelectTrigger>
            <SelectContent>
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
        <div class="col-span-2 flex items-center justify-between gap-3">
          <Label for="rule-transfer" class="flex flex-col items-start gap-0.5">
            <span>Também marcar como fora dos totais</span>
            <span class="text-subtle text-xs font-normal"
              >Para aplicações, resgates e transferências.</span
            >
          </Label>
          <Switch id="rule-transfer" v-model="form.markAsTransfer" />
        </div>
        <p
          v-if="preview"
          class="bg-muted text-muted-foreground col-span-2 rounded-[10px] px-3 py-2.5 text-[13px] leading-relaxed"
        >
          Atinge
          <strong class="text-foreground">
            {{ pluralize(preview.match_count, 'transação', 'transações') }}
          </strong>
          <template v-if="preview.examples.length">: {{ preview.examples.join(', ') }}</template>
        </p>
      </form>
      <DialogFooter class="sm:justify-between">
        <Button
          v-if="rule"
          variant="destructive"
          :disabled="remove.isPending.value"
          @click="deleteRule"
        >
          Apagar
        </Button>
        <div class="flex justify-end gap-2">
          <Button variant="ghost" @click="open = false">Cancelar</Button>
          <Button type="submit" form="rule-form" :disabled="save.isPending.value">Salvar</Button>
        </div>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
