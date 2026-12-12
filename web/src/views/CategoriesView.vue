<script setup lang="ts">
import { ArrowDown, ArrowUp, Plus, Tag } from '@lucide/vue'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { toast } from 'vue-sonner'

import { type Category, useCategories } from '@/api/categories'
import { useDashboard } from '@/api/dashboard'
import {
  type Rule,
  RULE_FIELD_LABELS,
  RULE_OPERATOR_LABELS,
  useMappings,
  useReorderRules,
  useRules,
  useSaveRule,
  useSetMapping,
} from '@/api/rules'
import CategoryDialog from '@/components/categories/CategoryDialog.vue'
import RuleDialog from '@/components/categories/RuleDialog.vue'
import CategoryLabel from '@/components/lumen/CategoryLabel.vue'
import EmptyState from '@/components/lumen/EmptyState.vue'
import MoneyAmount from '@/components/lumen/MoneyAmount.vue'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import PageHeader from '@/layout/PageHeader.vue'
import { currentMonthKey } from '@/lib/month'
import { pluralize } from '@/lib/text'

type Tab = 'categories' | 'rules' | 'mappings'

const route = useRoute()
const router = useRouter()
const tab = computed<Tab>({
  get: () =>
    ['rules', 'mappings'].includes(String(route.query.tab))
      ? (route.query.tab as Tab)
      : 'categories',
  set: (value) => void router.replace({ query: { ...route.query, tab: value } }),
})

const { data: categories } = useCategories()
const { data: dashboard } = useDashboard(currentMonthKey())
const { data: rules } = useRules()
const { data: mappings } = useMappings()
const saveRule = useSaveRule()
const reorder = useReorderRules()
const setMapping = useSetMapping()

const categoryDialogOpen = ref(false)
const editingCategory = ref<Category | null>(null)
const ruleDialogOpen = ref(false)
const editingRule = ref<Rule | null>(null)

const KIND_LABELS = { expense: 'Despesa', income: 'Receita', transfer: 'Fora dos totais' } as const

const spentThisMonth = computed(
  () =>
    new Map(
      (dashboard.value?.spending_by_category ?? []).map((item) => [
        item.category_id,
        Number(item.amount),
      ]),
    ),
)

const sortedCategories = computed(() =>
  [...(categories.value ?? [])].sort(
    (a, b) => a.kind.localeCompare(b.kind) || a.name.localeCompare(b.name),
  ),
)

function editCategory(category: Category | null): void {
  editingCategory.value = category
  categoryDialogOpen.value = true
}

function editRule(rule: Rule | null): void {
  editingRule.value = rule
  ruleDialogOpen.value = true
}

function openNew(): void {
  if (tab.value === 'rules') editRule(null)
  else editCategory(null)
}

function move(index: number, delta: number): void {
  const ids = (rules.value ?? []).map((rule) => rule.id)
  const target = index + delta
  if (target < 0 || target >= ids.length) return
  ;[ids[index], ids[target]] = [ids[target]!, ids[index]!]
  reorder.mutate(ids, { onError: (error) => toast.error(error.message) })
}

function toggleRule(rule: Rule, active: boolean): void {
  saveRule.mutate(
    { id: rule.id, is_active: active },
    { onError: (error) => toast.error(error.message) },
  )
}

function mappingValue(mapping: { is_custom: boolean; category: Category | null }): string {
  if (!mapping.is_custom) return 'default'
  return mapping.category ? String(mapping.category.id) : 'none'
}

function changeMapping(pluggyCategoryId: string, value: unknown): void {
  const categoryId = value === 'default' ? 'default' : value === 'none' ? null : Number(value)
  setMapping.mutate(
    { pluggyCategoryId, categoryId },
    {
      onSuccess: () => toast.success('Mapeamento atualizado'),
      onError: (error) => toast.error(error.message),
    },
  )
}
</script>

<template>
  <PageHeader title="Categorias e regras">
    <template #actions>
      <Button v-if="tab !== 'mappings'" @click="openNew">
        <Plus />
        <span class="hidden sm:inline">{{
          tab === 'rules' ? 'Nova regra' : 'Nova categoria'
        }}</span>
      </Button>
    </template>
  </PageHeader>

  <Tabs v-model="tab">
    <TabsList variant="line" class="w-full justify-start border-b">
      <TabsTrigger value="categories" class="flex-none px-4">Categorias</TabsTrigger>
      <TabsTrigger value="rules" class="flex-none px-4">Regras</TabsTrigger>
      <TabsTrigger value="mappings" class="flex-none px-4">Mapeamento Pluggy</TabsTrigger>
    </TabsList>

    <TabsContent value="categories" class="pt-5">
      <div class="grid grid-cols-[repeat(auto-fill,minmax(240px,1fr))] gap-3">
        <button
          v-for="category in sortedCategories"
          :key="category.id"
          type="button"
          class="bg-card hover:border-border-strong flex cursor-pointer flex-col gap-3 rounded-lg border p-4 text-left"
          @click="editCategory(category)"
        >
          <span class="flex items-center gap-2.5">
            <span class="size-8 shrink-0 rounded-[10px]" :style="{ background: category.color }" />
            <span class="flex min-w-0 flex-col gap-0.5">
              <span class="truncate text-[15px] font-semibold">{{ category.name }}</span>
              <span class="text-subtle text-xs">{{ KIND_LABELS[category.kind] }}</span>
            </span>
          </span>
          <span class="text-muted-foreground flex justify-between text-[13px]">
            <span>Gasto neste mês</span>
            <MoneyAmount
              :amount="spentThisMonth.get(category.id) ?? 0"
              class="text-foreground font-semibold"
            />
          </span>
        </button>
      </div>
    </TabsContent>

    <TabsContent value="rules" class="flex flex-col gap-3 pt-5">
      <p class="text-muted-foreground text-sm leading-relaxed">
        As regras rodam de cima para baixo em cada transação e vencem o mapeamento da Pluggy. A
        primeira que bater decide a categoria. Categorias escolhidas à mão nunca são alteradas.
      </p>
      <section class="bg-card overflow-hidden rounded-lg border">
        <EmptyState
          v-if="!rules?.length"
          title="Nenhuma regra ainda"
          description="Crie regras aqui ou ao trocar a categoria de uma transação."
        >
          <template #icon><Tag /></template>
          <Button size="sm" @click="editRule(null)">Nova regra</Button>
        </EmptyState>
        <div
          v-for="(rule, index) in rules"
          :key="rule.id"
          :class="[
            'flex flex-wrap items-center gap-x-4 gap-y-2 border-t px-4 py-3 text-sm first:border-t-0',
            !rule.is_active && 'opacity-55',
          ]"
        >
          <span class="flex flex-col">
            <button
              type="button"
              class="text-subtle hover:text-foreground cursor-pointer disabled:opacity-30"
              :disabled="index === 0 || reorder.isPending.value"
              :aria-label="`Subir regra ${index + 1}`"
              @click="move(index, -1)"
            >
              <ArrowUp class="size-4" />
            </button>
            <button
              type="button"
              class="text-subtle hover:text-foreground cursor-pointer disabled:opacity-30"
              :disabled="index === (rules?.length ?? 0) - 1 || reorder.isPending.value"
              :aria-label="`Descer regra ${index + 1}`"
              @click="move(index, 1)"
            >
              <ArrowDown class="size-4" />
            </button>
          </span>
          <button
            type="button"
            class="flex min-w-0 flex-[1_1_280px] cursor-pointer flex-wrap items-center gap-2 text-left"
            @click="editRule(rule)"
          >
            <span class="text-muted-foreground">
              {{ RULE_FIELD_LABELS[rule.field] }} {{ RULE_OPERATOR_LABELS[rule.operator] }}
            </span>
            <code class="bg-muted rounded-md border px-1.5 py-0.5 text-xs">{{ rule.pattern }}</code>
            <span class="text-subtle">→</span>
            <CategoryLabel
              :name="rule.category.name"
              :color="rule.category.color"
              class="font-medium"
            />
            <Badge v-if="rule.mark_as_transfer">e fora dos totais</Badge>
          </button>
          <span class="text-muted-foreground tabular text-[13px]">
            {{ pluralize(rule.match_count, 'transação', 'transações') }}
          </span>
          <Switch
            :model-value="rule.is_active"
            :aria-label="`Regra ${rule.pattern} ativa`"
            @update:model-value="(value) => toggleRule(rule, Boolean(value))"
          />
        </div>
      </section>
    </TabsContent>

    <TabsContent value="mappings" class="flex flex-col gap-3 pt-5">
      <p class="text-muted-foreground text-sm leading-relaxed">
        A Pluggy envia uma categoria em cada transação. Escolha para qual categoria sua ela vai;
        "Padrão" usa a sugestão do Lumen.
      </p>
      <section class="bg-card overflow-hidden rounded-lg border">
        <EmptyState
          v-if="!mappings?.length"
          title="Nada para mapear ainda"
          description="As categorias da Pluggy aparecem aqui quando houver transações importadas."
        >
          <template #icon><Tag /></template>
        </EmptyState>
        <div
          v-for="mapping in mappings"
          :key="mapping.pluggy_category_id"
          class="flex flex-wrap items-center gap-x-4 gap-y-2 border-t px-5 py-3 first:border-t-0"
        >
          <span class="flex min-w-0 flex-[1_1_220px] flex-col gap-0.5">
            <span class="text-sm font-medium">{{ mapping.name }}</span>
            <span class="text-subtle text-xs">
              <template v-if="mapping.parent_name">{{ mapping.parent_name }} · </template>
              {{ pluralize(mapping.transaction_count, 'transação', 'transações') }}
            </span>
          </span>
          <Select
            :model-value="mappingValue(mapping)"
            @update:model-value="(value) => changeMapping(mapping.pluggy_category_id, value)"
          >
            <SelectTrigger class="w-60" :aria-label="`Categoria para ${mapping.name}`">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="default">
                Padrão{{
                  !mapping.is_custom && mapping.category
                    ? ` (${mapping.category.name})`
                    : ' (sem categoria)'
                }}
              </SelectItem>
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
      </section>
    </TabsContent>
  </Tabs>

  <CategoryDialog v-model:open="categoryDialogOpen" :category="editingCategory" />
  <RuleDialog v-model:open="ruleDialogOpen" :rule="editingRule" />
</template>
