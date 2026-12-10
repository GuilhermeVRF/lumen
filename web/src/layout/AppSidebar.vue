<script setup lang="ts">
import { PanelLeftClose, PanelLeftOpen } from '@lucide/vue'
import { useLocalStorage } from '@vueuse/core'

import LumenLogo from '@/components/brand/LumenLogo.vue'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { MAIN_NAV, SETTINGS_NAV } from '@/layout/navigation'
import UserMenu from '@/layout/UserMenu.vue'

const collapsed = useLocalStorage('lumen-sidebar-collapsed', false)

function linkClass(isActive: boolean): string[] {
  return [
    'flex h-10 items-center gap-3 rounded-[10px] px-3 text-sm font-medium transition-colors',
    isActive
      ? 'bg-sidebar-accent text-sidebar-accent-foreground font-semibold [&_svg]:text-primary-text'
      : 'text-muted-foreground hover:bg-muted hover:text-foreground',
  ]
}
</script>

<template>
  <nav
    aria-label="Navegação principal"
    :class="[
      'bg-sidebar border-sidebar-border sticky top-0 hidden h-svh shrink-0 flex-col gap-5 border-r py-5 transition-[width] md:flex',
      collapsed ? 'w-[72px] px-3' : 'w-[248px] px-4',
    ]"
  >
    <RouterLink :to="{ name: 'overview' }" class="px-1.5 py-1" aria-label="Lumen, visão geral">
      <LumenLogo :size="32" :with-wordmark="!collapsed" />
    </RouterLink>

    <div class="flex flex-col gap-0.5">
      <Tooltip v-for="item in MAIN_NAV" :key="item.routeName" :disabled="!collapsed">
        <TooltipTrigger as-child>
          <RouterLink
            v-slot="{ href, navigate, isExactActive: isActive }"
            :to="{ name: item.routeName }"
            custom
          >
            <a
              :href="href"
              :class="linkClass(isActive)"
              :aria-current="isActive ? 'page' : undefined"
              :aria-label="collapsed ? item.label : undefined"
              @click="navigate"
            >
              <component :is="item.icon" class="size-[18px] shrink-0" aria-hidden="true" />
              <span v-if="!collapsed">{{ item.label }}</span>
            </a>
          </RouterLink>
        </TooltipTrigger>
        <TooltipContent side="right">{{ item.label }}</TooltipContent>
      </Tooltip>
    </div>

    <div class="mt-auto flex flex-col gap-0.5">
      <RouterLink
        v-slot="{ href, navigate, isExactActive: isActive }"
        :to="{ name: SETTINGS_NAV.routeName }"
        custom
      >
        <a
          :href="href"
          :class="linkClass(isActive)"
          :aria-current="isActive ? 'page' : undefined"
          :aria-label="collapsed ? SETTINGS_NAV.label : undefined"
          @click="navigate"
        >
          <component :is="SETTINGS_NAV.icon" class="size-[18px] shrink-0" aria-hidden="true" />
          <span v-if="!collapsed">{{ SETTINGS_NAV.label }}</span>
        </a>
      </RouterLink>
      <button
        type="button"
        :class="linkClass(false)"
        :aria-label="collapsed ? 'Expandir menu' : 'Recolher menu'"
        :aria-expanded="!collapsed"
        @click="collapsed = !collapsed"
      >
        <PanelLeftOpen v-if="collapsed" class="size-[18px] shrink-0" aria-hidden="true" />
        <PanelLeftClose v-else class="size-[18px] shrink-0" aria-hidden="true" />
        <span v-if="!collapsed">Recolher</span>
      </button>
      <UserMenu :collapsed="collapsed" />
    </div>
  </nav>
</template>
