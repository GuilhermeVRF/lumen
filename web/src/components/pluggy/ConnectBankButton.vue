<script setup lang="ts">
import { Plus, RefreshCw } from '@lucide/vue'
import { ref } from 'vue'
import { toast } from 'vue-sonner'

import { createConnectToken, useRegisterConnection } from '@/api/pluggy'
import { Button, type ButtonVariants } from '@/components/ui/button'
import { useTheme } from '@/composables/useTheme'

const props = withDefaults(
  defineProps<{
    /** Lumen id of an existing connection: opens the widget in update (reconnect) mode. */
    itemId?: number
    pluggyItemId?: string
    variant?: ButtonVariants['variant']
    size?: ButtonVariants['size']
  }>(),
  { itemId: undefined, pluggyItemId: undefined, variant: 'default', size: 'default' },
)

const opening = ref(false)
const register = useRegisterConnection()
const { isDark } = useTheme()

async function open(): Promise<void> {
  opening.value = true
  try {
    const [{ PluggyConnect }, token] = await Promise.all([
      // The widget SDK is large; load it only when the user actually connects a bank.
      import('pluggy-connect-sdk'),
      createConnectToken(props.itemId),
    ])
    const widget = new PluggyConnect({
      connectToken: token.access_token,
      includeSandbox: token.include_sandbox,
      updateItem: props.pluggyItemId,
      language: 'pt',
      theme: isDark.value ? 'dark' : 'light',
      onSuccess: ({ item }) => onConnected(item.id),
      onError: ({ message }) => {
        toast.error('A conexão não foi concluída.', { description: message })
      },
    })
    await widget.init()
  } catch (error) {
    toast.error('Não foi possível abrir a conexão com o banco.', {
      description: error instanceof Error ? error.message : undefined,
    })
  } finally {
    opening.value = false
  }
}

function onConnected(pluggyItemId: string): void {
  const pending = toast.loading('Importando suas contas e transações…')
  register.mutate(pluggyItemId, {
    onSuccess: (result) =>
      toast.success(`${result.item.connector_name} conectado`, {
        id: pending,
        description: `${result.created} transações importadas.`,
      }),
    onError: (error) => toast.error(error.message, { id: pending }),
  })
}
</script>

<template>
  <Button :variant="variant" :size="size" :disabled="opening" @click="open">
    <RefreshCw v-if="itemId" />
    <Plus v-else />
    <slot>{{ itemId ? 'Reconectar' : 'Conectar banco' }}</slot>
  </Button>
</template>
