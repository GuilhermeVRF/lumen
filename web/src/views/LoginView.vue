<script setup lang="ts">
import { reactive } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useLogin } from '@/api/auth'
import LumenLogo from '@/components/brand/LumenLogo.vue'
import AlertBanner from '@/components/lumen/AlertBanner.vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import ThemeToggle from '@/layout/ThemeToggle.vue'
import { safeRedirect } from '@/lib/redirect'

const route = useRoute()
const router = useRouter()
const login = useLogin()

const form = reactive({ email: '', password: '', remember: true })

function submit(): void {
  login.mutate(form, {
    onSuccess: () => router.replace(safeRedirect(route.query.redirect)),
  })
}
</script>

<template>
  <div class="flex min-h-svh flex-wrap">
    <main class="flex min-w-0 flex-[1_1_480px] flex-col px-6 py-8">
      <div class="mx-auto flex w-full max-w-[400px] items-center justify-between">
        <LumenLogo :size="32" />
        <ThemeToggle />
      </div>
      <div class="flex flex-1 items-center justify-center py-12">
        <form class="flex w-full max-w-[400px] flex-col gap-5" @submit.prevent="submit">
          <div class="flex flex-col gap-2">
            <h1 class="font-heading text-[32px] font-bold tracking-[-0.03em]">
              Bem-vindo de volta
            </h1>
            <p class="text-muted-foreground text-[15px]">Entre para ver como está o seu mês.</p>
          </div>

          <AlertBanner v-if="login.isError.value" tone="error">
            {{ login.error.value?.message }}
          </AlertBanner>

          <div class="flex flex-col gap-1.5">
            <Label for="login-email">E-mail</Label>
            <Input
              id="login-email"
              v-model="form.email"
              type="email"
              autocomplete="username"
              required
              class="h-11 text-[15px]"
            />
          </div>
          <div class="flex flex-col gap-1.5">
            <Label for="login-password">Senha</Label>
            <Input
              id="login-password"
              v-model="form.password"
              type="password"
              autocomplete="current-password"
              required
              class="h-11 text-[15px]"
            />
          </div>
          <label class="text-muted-foreground flex items-center gap-2 text-sm">
            <input v-model="form.remember" type="checkbox" class="accent-primary size-4" />
            Manter conectado neste dispositivo
          </label>
          <Button type="submit" size="lg" class="w-full" :disabled="login.isPending.value">
            {{ login.isPending.value ? 'Entrando…' : 'Entrar' }}
          </Button>
          <p class="text-subtle text-[13px] leading-relaxed">
            O Lumen é de uso pessoal: a conta é criada pelo terminal com
            <code class="bg-muted rounded px-1.5 py-0.5 text-xs">make create-user</code>.
          </p>
        </form>
      </div>
    </main>

    <aside
      class="flex min-w-0 flex-[1_1_480px] flex-col justify-center bg-[#1c1917] p-12 text-[#f5f5f4]"
    >
      <div class="flex max-w-[460px] flex-col gap-7">
        <svg width="72" height="72" viewBox="0 0 48 48" aria-hidden="true">
          <rect width="48" height="48" rx="12" fill="#292524" />
          <path
            d="M16 12v19a5 5 0 0 0 5 5h13"
            fill="none"
            stroke="#FAFAF9"
            stroke-width="5"
            stroke-linecap="round"
          />
          <circle cx="33" cy="15.5" r="5" fill="#F5A524" />
        </svg>
        <p class="font-heading text-4xl leading-tight font-semibold tracking-[-0.03em]">
          Seus bancos num lugar só, atualizados sozinhos.
        </p>
        <p class="text-base leading-relaxed text-[#a8a29e]">
          Conexão pelo Open Finance: você autoriza no app do banco e o Lumen só lê. Nenhuma senha de
          banco fica guardada aqui.
        </p>
      </div>
    </aside>
  </div>
</template>
