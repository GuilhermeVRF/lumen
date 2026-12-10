<script setup lang="ts">
import { LogOut } from '@lucide/vue'
import { computed } from 'vue'

import { useMe } from '@/api/auth'
import { Button } from '@/components/ui/button'
import { useSignOut } from '@/composables/useSignOut'

defineProps<{ collapsed: boolean }>()

const { data: user } = useMe()
const { signOut, isSigningOut } = useSignOut()

const initials = computed(() =>
  (user.value?.name ?? '')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]!.toUpperCase())
    .join(''),
)
</script>

<template>
  <div
    v-if="user"
    :class="[
      'border-sidebar-border flex items-center gap-2.5 border-t pt-3',
      collapsed ? 'flex-col' : 'px-1',
    ]"
  >
    <span
      class="bg-primary text-primary-foreground flex size-8 shrink-0 items-center justify-center rounded-full text-xs font-bold"
      :title="collapsed ? user.name : undefined"
      aria-hidden="true"
    >
      {{ initials }}
    </span>
    <span v-if="!collapsed" class="flex min-w-0 flex-1 flex-col">
      <span class="truncate text-sm font-semibold">{{ user.name }}</span>
      <span class="text-subtle truncate text-xs">{{ user.email }}</span>
    </span>
    <Button
      variant="ghost"
      size="icon-sm"
      aria-label="Sair"
      :disabled="isSigningOut"
      @click="signOut"
    >
      <LogOut />
    </Button>
  </div>
</template>
