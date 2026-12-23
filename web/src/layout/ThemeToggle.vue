<script setup lang="ts">
import { Moon, Sun } from '@lucide/vue'

import { Button } from '@/components/ui/button'
import { useTheme } from '@/composables/useTheme'

const { isDark, toggle } = useTheme()
</script>

<template>
  <Button
    variant="ghost"
    size="icon"
    :aria-label="isDark ? 'Usar tema claro' : 'Usar tema escuro'"
    @click="toggle"
  >
    <Sun v-if="isDark" class="size-[18px]" />
    <Moon v-else class="size-[18px]" />
  </Button>
</template>
