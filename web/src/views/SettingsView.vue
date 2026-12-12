<script setup lang="ts">
import { Download, Monitor, Moon, Sun } from '@lucide/vue'
import { computed, reactive, ref, watch } from 'vue'
import { toast } from 'vue-sonner'

import { useChangePassword, useMe, useUpdateProfile } from '@/api/auth'
import { needsReconnect, useBankConnections } from '@/api/pluggy'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { type ThemePreference, useTheme } from '@/composables/useTheme'
import PageHeader from '@/layout/PageHeader.vue'
import { formatDateTime } from '@/lib/format'
import { currentMonthKey } from '@/lib/month'
import { pluralize } from '@/lib/text'

const { preference } = useTheme()
const { data: user } = useMe()
const { data: connections } = useBankConnections()
const updateProfile = useUpdateProfile()
const changePassword = useChangePassword()

const THEMES: { value: ThemePreference; label: string; icon: typeof Sun }[] = [
  { value: 'light', label: 'Claro', icon: Sun },
  { value: 'dark', label: 'Escuro', icon: Moon },
  { value: 'auto', label: 'Sistema', icon: Monitor },
]

const name = ref('')
watch(user, (current) => (name.value = current?.name ?? ''), { immediate: true })

const passwords = reactive({ current: '', next: '', confirm: '' })

const pluggy = computed(() => {
  const list = connections.value ?? []
  const syncs = list.map((item) => item.last_synced_at).filter(Boolean) as string[]
  return {
    total: list.length,
    broken: list.filter(needsReconnect).length,
    accounts: list.reduce((sum, item) => sum + item.accounts.length, 0),
    lastSync: syncs.sort().at(-1),
  }
})

const webhookUrl = `${window.location.origin}/api/webhooks/pluggy`

function saveProfile(): void {
  updateProfile.mutate(name.value.trim(), {
    onSuccess: () => toast.success('Perfil atualizado'),
    onError: (error) => toast.error(error.message),
  })
}

function savePassword(): void {
  if (passwords.next !== passwords.confirm) {
    toast.error('A confirmação não bate com a nova senha.')
    return
  }
  changePassword.mutate(
    { currentPassword: passwords.current, newPassword: passwords.next },
    {
      onSuccess: () => {
        toast.success('Senha alterada')
        Object.assign(passwords, { current: '', next: '', confirm: '' })
      },
      onError: (error) => toast.error(error.message),
    },
  )
}
</script>

<template>
  <PageHeader title="Configurações" />

  <div class="grid items-start gap-5 lg:grid-cols-2">
    <div class="flex min-w-0 flex-col gap-5">
      <section class="bg-card flex flex-col gap-3.5 rounded-lg border p-6">
        <h2 class="text-base font-semibold">Aparência</h2>
        <div
          class="flex w-max overflow-hidden rounded-[10px] border"
          role="radiogroup"
          aria-label="Tema"
        >
          <button
            v-for="theme in THEMES"
            :key="theme.value"
            type="button"
            role="radio"
            :aria-checked="preference === theme.value"
            :class="[
              'flex h-10 cursor-pointer items-center gap-2 px-4 text-[13px] font-semibold',
              preference === theme.value
                ? 'bg-foreground text-background'
                : 'bg-card text-muted-foreground',
            ]"
            @click="preference = theme.value"
          >
            <component :is="theme.icon" class="size-4" aria-hidden="true" />
            {{ theme.label }}
          </button>
        </div>
        <span class="text-subtle text-[13px]"
          >“Sistema” segue a preferência do seu dispositivo.</span
        >
      </section>

      <section class="bg-card flex flex-col gap-3.5 rounded-lg border p-6">
        <h2 class="text-base font-semibold">Perfil</h2>
        <form class="flex flex-col gap-3.5" @submit.prevent="saveProfile">
          <div class="flex flex-col gap-1.5">
            <Label for="profile-name">Nome</Label>
            <Input id="profile-name" v-model="name" required maxlength="120" autocomplete="name" />
          </div>
          <div class="flex flex-col gap-1.5">
            <Label for="profile-email">E-mail</Label>
            <Input id="profile-email" :model-value="user?.email" readonly class="bg-muted" />
          </div>
          <Button type="submit" class="self-start" :disabled="updateProfile.isPending.value">
            Salvar
          </Button>
        </form>
      </section>

      <section class="bg-card flex flex-col gap-3.5 rounded-lg border p-6">
        <h2 class="text-base font-semibold">Trocar senha</h2>
        <form class="flex flex-col gap-3.5" @submit.prevent="savePassword">
          <div class="flex flex-col gap-1.5">
            <Label for="password-current">Senha atual</Label>
            <Input
              id="password-current"
              v-model="passwords.current"
              type="password"
              autocomplete="current-password"
              required
            />
          </div>
          <div class="grid gap-3 sm:grid-cols-2">
            <div class="flex flex-col gap-1.5">
              <Label for="password-new">Nova senha</Label>
              <Input
                id="password-new"
                v-model="passwords.next"
                type="password"
                autocomplete="new-password"
                minlength="10"
                required
              />
            </div>
            <div class="flex flex-col gap-1.5">
              <Label for="password-confirm">Confirmar</Label>
              <Input
                id="password-confirm"
                v-model="passwords.confirm"
                type="password"
                autocomplete="new-password"
                required
              />
            </div>
          </div>
          <span class="text-subtle text-xs">Pelo menos 10 caracteres.</span>
          <Button
            type="submit"
            variant="outline"
            class="self-start"
            :disabled="changePassword.isPending.value"
          >
            Trocar senha
          </Button>
        </form>
      </section>
    </div>

    <div class="flex min-w-0 flex-col gap-5">
      <section class="bg-card flex flex-col gap-3.5 rounded-lg border p-6">
        <div class="flex items-center justify-between gap-3">
          <h2 class="text-base font-semibold">Open Finance (Pluggy)</h2>
          <Badge v-if="!pluggy.total">Nenhum banco</Badge>
          <Badge v-else-if="pluggy.broken" variant="expense">
            {{ pluralize(pluggy.broken, 'precisa', 'precisam') }} reconectar
          </Badge>
          <Badge v-else variant="income">Operando</Badge>
        </div>
        <dl
          class="grid grid-cols-[112px_minmax(0,1fr)] gap-x-3 sm:grid-cols-[140px_minmax(0,1fr)] gap-y-2.5 text-sm"
        >
          <dt class="text-subtle">Conexões</dt>
          <dd>
            {{ pluralize(pluggy.total, 'banco', 'bancos') }} ·
            {{ pluralize(pluggy.accounts, 'conta', 'contas') }}
          </dd>
          <dt class="text-subtle">Última leitura</dt>
          <dd>{{ pluggy.lastSync ? formatDateTime(pluggy.lastSync) : '—' }}</dd>
          <dt class="text-subtle">Webhook</dt>
          <dd class="min-w-0">
            <code class="bg-muted rounded-md border px-1.5 py-0.5 text-xs break-all">{{
              webhookUrl
            }}</code>
          </dd>
          <dt class="text-subtle">Checagem diária</dt>
          <dd>todo dia às 06:00 · últimos 30 dias</dd>
        </dl>
        <p class="text-subtle text-xs leading-relaxed">
          Cadastre a URL do webhook no dashboard da Pluggy com o header
          <code>X-Lumen-Webhook-Secret</code>. Ela precisa ser HTTPS pública (funciona depois do
          deploy).
        </p>
        <RouterLink :to="{ name: 'accounts' }" class="self-start">
          <Button variant="outline" size="sm">Gerenciar contas</Button>
        </RouterLink>
      </section>

      <section class="bg-card flex flex-col gap-3.5 rounded-lg border p-6">
        <h2 class="text-base font-semibold">Seus dados</h2>
        <p class="text-muted-foreground text-sm leading-relaxed">
          Baixe suas transações em CSV, pronto para abrir no Excel, LibreOffice ou Google Planilhas.
        </p>
        <div class="flex flex-wrap gap-2">
          <a :href="`/api/transactions/export.csv?month=${currentMonthKey()}`" download>
            <Button variant="outline" size="sm" as="span"><Download />Mês atual</Button>
          </a>
          <a href="/api/transactions/export.csv" download>
            <Button variant="outline" size="sm" as="span"><Download />Tudo</Button>
          </a>
        </div>
      </section>
    </div>
  </div>
</template>
