<script setup lang="ts">
import { Landmark, Plus, RefreshCw } from '@lucide/vue'
import { ref } from 'vue'
import { toast } from 'vue-sonner'

import AlertBanner from '@/components/lumen/AlertBanner.vue'
import BudgetBar from '@/components/lumen/BudgetBar.vue'
import CategoryLabel from '@/components/lumen/CategoryLabel.vue'
import EmptyState from '@/components/lumen/EmptyState.vue'
import FilterChips from '@/components/lumen/FilterChips.vue'
import KpiCard from '@/components/lumen/KpiCard.vue'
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
  DialogTrigger,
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
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from '@/components/ui/sheet'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { DEFAULT_CATEGORY_COLORS } from '@/lib/categories'
import PageHeader from '@/layout/PageHeader.vue'

type Filter = 'all' | 'in' | 'out' | 'transfer'

const filter = ref<Filter>('all')
const filterOptions: { value: Filter; label: string }[] = [
  { value: 'all', label: 'Todas' },
  { value: 'in', label: 'Entradas' },
  { value: 'out', label: 'Saídas' },
  { value: 'transfer', label: 'Fora dos totais' },
]
const outsideTotals = ref(true)
const category = ref('Alimentação')

const swatches = [
  'background',
  'card',
  'muted',
  'border',
  'foreground',
  'muted-foreground',
  'subtle',
  'primary',
  'primary-text',
  'accent',
  'income',
  'income-soft',
  'expense',
  'expense-soft',
  'warning-ink',
  'warning-soft',
  'info',
  'info-soft',
]

const budgetProgress = 10 / 31

function showToast(): void {
  toast.success('Regra criada · 3 transações atualizadas', {
    action: { label: 'Desfazer', onClick: () => undefined },
  })
}
</script>

<template>
  <PageHeader title="Styleguide" subtitle="Componentes do Lumen · só em desenvolvimento" />

  <section class="flex flex-col gap-3">
    <h2 class="text-subtle text-xs font-semibold tracking-[0.06em] uppercase">Cores</h2>
    <div class="grid grid-cols-3 gap-2 sm:grid-cols-6 lg:grid-cols-9">
      <div v-for="token in swatches" :key="token" class="flex flex-col gap-1.5">
        <span class="h-12 rounded-lg border" :style="{ background: `var(--${token})` }" />
        <code class="text-muted-foreground truncate text-[11px]">--{{ token }}</code>
      </div>
    </div>
  </section>

  <div class="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
    <section class="bg-card flex flex-col gap-4 rounded-lg border p-6">
      <h2 class="text-subtle text-xs font-semibold tracking-[0.06em] uppercase">Botões</h2>
      <div class="flex flex-wrap gap-2.5">
        <Button><Plus />Conectar banco</Button>
        <Button variant="outline">Sincronizar</Button>
        <Button variant="ghost">Cancelar</Button>
      </div>
      <div class="flex flex-wrap items-center gap-2.5">
        <Button size="sm">Salvar</Button>
        <Button size="sm" variant="outline">Filtrar</Button>
        <Button size="sm" variant="destructive">Desconectar</Button>
        <Button size="icon" variant="outline" aria-label="Atualizar"><RefreshCw /></Button>
        <Button variant="link">Ver todas</Button>
      </div>
    </section>

    <section class="bg-card flex flex-col gap-4 rounded-lg border p-6">
      <h2 class="text-subtle text-xs font-semibold tracking-[0.06em] uppercase">Campos</h2>
      <div class="flex flex-col gap-1.5">
        <Label for="sg-description">Descrição</Label>
        <Input id="sg-description" default-value="Padaria Estrela" />
      </div>
      <div class="grid grid-cols-2 gap-3">
        <div class="flex flex-col gap-1.5">
          <Label for="sg-amount">Valor</Label>
          <Input id="sg-amount" class="tabular" default-value="R$ 18,50" />
        </div>
        <div class="flex flex-col gap-1.5">
          <Label>Categoria</Label>
          <Select v-model="category">
            <SelectTrigger class="w-full"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem v-for="(_, name) in DEFAULT_CATEGORY_COLORS" :key="name" :value="name">
                {{ name }}
              </SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>
      <div class="flex items-center justify-between gap-3">
        <Label for="sg-outside">Fora dos totais (transferência)</Label>
        <Switch id="sg-outside" v-model="outsideTotals" />
      </div>
    </section>

    <section class="bg-card flex flex-col gap-4 rounded-lg border p-6">
      <h2 class="text-subtle text-xs font-semibold tracking-[0.06em] uppercase">
        Status e filtros
      </h2>
      <div class="flex flex-wrap gap-2">
        <Badge variant="income">Pago</Badge>
        <Badge variant="warning">Pendente</Badge>
        <Badge variant="expense">Atrasado</Badge>
        <Badge variant="info">Sincronizando</Badge>
        <Badge>Manual</Badge>
      </div>
      <FilterChips v-model="filter" :options="filterOptions" label="Tipo de transação" />
      <div class="flex flex-wrap gap-2">
        <CategoryLabel chip name="Alimentação" :color="DEFAULT_CATEGORY_COLORS['Alimentação']" />
        <CategoryLabel chip name="Transporte" :color="DEFAULT_CATEGORY_COLORS.Transporte" />
        <CategoryLabel chip />
      </div>
    </section>
  </div>

  <div class="grid grid-cols-[repeat(auto-fit,minmax(220px,1fr))] gap-4">
    <KpiCard label="Saldo em contas">
      <MoneyAmount :amount="16758.47" />
      <template #hint>Fatura aberta: <MoneyAmount :amount="2364.9" /></template>
    </KpiCard>
    <KpiCard label="Entradas">
      <MoneyAmount :amount="9150" class="text-income" />
      <template #hint><Badge variant="income" class="tabular">▲ 7,6%</Badge>vs. 1–10/nov</template>
    </KpiCard>
    <KpiCard label="Saídas">
      <MoneyAmount :amount="3726.12" class="text-expense" />
      <template #hint><Badge variant="expense" class="tabular">▲ 9,3%</Badge>vs. 1–10/nov</template>
    </KpiCard>
    <KpiCard label="Resultado do mês">
      <MoneyAmount :amount="5423.88" direction="in" class="text-foreground" />
      <template #hint>Previsão em 31/12: <MoneyAmount :amount="4635.08" direction="in" /></template>
    </KpiCard>
  </div>

  <div class="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
    <section class="bg-card flex flex-col gap-3 rounded-lg border p-6">
      <h2 class="text-subtle text-xs font-semibold tracking-[0.06em] uppercase">Valores</h2>
      <div class="flex flex-col items-end gap-1 text-[15px] font-semibold">
        <MoneyAmount :amount="2200" direction="out" />
        <MoneyAmount :amount="54.9" direction="out" />
        <MoneyAmount :amount="8500" direction="in" />
        <MoneyAmount :amount="1980.12" direction="out" muted />
      </div>
      <p class="text-muted-foreground text-[13px] leading-relaxed">
        Sinal explícito, cor e números tabulares. Transferências ficam esmaecidas.
      </p>
    </section>

    <section class="bg-card flex flex-col gap-4 rounded-lg border p-6">
      <h2 class="text-subtle text-xs font-semibold tracking-[0.06em] uppercase">Orçamento</h2>
      <BudgetBar
        name="Alimentação"
        :color="DEFAULT_CATEGORY_COLORS['Alimentação']"
        :spent="385.85"
        :limit="1200"
        :month-progress="budgetProgress"
      />
      <BudgetBar
        name="Assinaturas"
        :color="DEFAULT_CATEGORY_COLORS.Assinaturas"
        :spent="77.8"
        :limit="120"
        :month-progress="budgetProgress"
      />
      <BudgetBar
        name="Lazer"
        :color="DEFAULT_CATEGORY_COLORS.Lazer"
        :spent="438"
        :limit="400"
        :month-progress="budgetProgress"
      />
    </section>

    <section class="bg-card flex flex-col gap-4 rounded-lg border p-6">
      <h2 class="text-subtle text-xs font-semibold tracking-[0.06em] uppercase">Carregando</h2>
      <div class="flex items-center gap-4">
        <Skeleton class="h-3.5 w-16" />
        <Skeleton class="h-3.5 flex-1" />
        <Skeleton class="h-3.5 w-24" />
      </div>
      <div class="flex items-center gap-4">
        <Skeleton class="size-9 rounded-[10px]" />
        <div class="flex flex-1 flex-col gap-2">
          <Skeleton class="h-3.5 w-3/4" />
          <Skeleton class="h-3 w-1/2" />
        </div>
      </div>
    </section>
  </div>

  <div class="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
    <section class="bg-card flex flex-col gap-4 rounded-lg border p-6">
      <h2 class="text-subtle text-xs font-semibold tracking-[0.06em] uppercase">Avisos</h2>
      <AlertBanner>
        <strong>Itaú desatualizado há 3 dias.</strong> O banco pediu uma nova autorização.
        <template #actions><Button size="sm" variant="outline">Reconectar</Button></template>
      </AlertBanner>
      <AlertBanner tone="error">Não foi possível falar com a Pluggy.</AlertBanner>
      <Button variant="outline" class="self-start" @click="showToast">Mostrar toast</Button>
    </section>

    <section class="bg-card rounded-lg border">
      <EmptyState
        title="Nenhum banco conectado"
        description="Conecte sua conta pelo Open Finance e as transações aparecem aqui sozinhas."
      >
        <template #icon><Landmark /></template>
        <Button size="sm">Conectar banco</Button>
      </EmptyState>
    </section>

    <section class="bg-card flex flex-col gap-4 rounded-lg border p-6">
      <h2 class="text-subtle text-xs font-semibold tracking-[0.06em] uppercase">Sobreposições</h2>
      <div class="flex flex-wrap gap-2.5">
        <Dialog>
          <DialogTrigger as-child><Button variant="outline">Abrir modal</Button></DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Conciliar “Condomínio”</DialogTitle>
              <DialogDescription>Escolha a transação real que pagou esta conta.</DialogDescription>
            </DialogHeader>
            <DialogFooter>
              <Button variant="ghost">Cancelar</Button>
              <Button>Confirmar pagamento</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
        <Sheet>
          <SheetTrigger as-child><Button variant="outline">Abrir painel</Button></SheetTrigger>
          <SheetContent>
            <SheetHeader>
              <SheetTitle>Detalhes</SheetTitle>
              <SheetDescription>Painel lateral usado no detalhe da transação.</SheetDescription>
            </SheetHeader>
          </SheetContent>
        </Sheet>
      </div>
      <Tabs default-value="planned">
        <TabsList variant="line">
          <TabsTrigger value="planned">Contas planejadas</TabsTrigger>
          <TabsTrigger value="budget">Orçamento</TabsTrigger>
        </TabsList>
        <TabsContent value="planned" class="text-muted-foreground pt-3 text-sm">
          Conteúdo da aba de planejados.
        </TabsContent>
        <TabsContent value="budget" class="text-muted-foreground pt-3 text-sm">
          Conteúdo da aba de orçamento.
        </TabsContent>
      </Tabs>
    </section>
  </div>
</template>
