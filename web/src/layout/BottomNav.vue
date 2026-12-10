<script setup lang="ts">
import { Ellipsis, LogOut } from '@lucide/vue'
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'

import { Sheet, SheetContent, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { useSignOut } from '@/composables/useSignOut'
import { MAIN_NAV, SETTINGS_NAV } from '@/layout/navigation'

const route = useRoute()
const moreOpen = ref(false)
const { signOut } = useSignOut()

const primaryItems = MAIN_NAV.filter((item) => item.mobilePrimary)
const moreItems = [...MAIN_NAV.filter((item) => !item.mobilePrimary), SETTINGS_NAV]

const moreActive = computed(() => moreItems.some((item) => item.routeName === route.name))

function tabClass(isActive: boolean): string[] {
  return [
    'flex min-h-14 flex-1 flex-col items-center justify-center gap-1 text-[11px] font-medium',
    isActive ? 'text-foreground font-semibold [&_svg]:text-primary-text' : 'text-subtle',
  ]
}
</script>

<template>
  <nav
    aria-label="Navegação"
    class="bg-card fixed inset-x-0 bottom-0 z-40 flex border-t px-2 pt-1 pb-[max(0.75rem,env(safe-area-inset-bottom))] md:hidden"
  >
    <RouterLink
      v-for="item in primaryItems"
      :key="item.routeName"
      v-slot="{ href, navigate, isExactActive: isActive }"
      :to="{ name: item.routeName }"
      custom
    >
      <a
        :href="href"
        :class="tabClass(isActive)"
        :aria-current="isActive ? 'page' : undefined"
        @click="navigate"
      >
        <component :is="item.icon" class="size-[22px]" aria-hidden="true" />
        {{ item.shortLabel }}
      </a>
    </RouterLink>
    <button
      type="button"
      :class="tabClass(moreActive)"
      aria-haspopup="dialog"
      @click="moreOpen = true"
    >
      <Ellipsis class="size-[22px]" aria-hidden="true" />
      Mais
    </button>
  </nav>

  <Sheet v-model:open="moreOpen">
    <SheetContent side="bottom" class="rounded-t-2xl pb-8">
      <SheetHeader>
        <SheetTitle>Mais</SheetTitle>
      </SheetHeader>
      <div class="flex flex-col gap-1 px-4">
        <RouterLink
          v-for="item in moreItems"
          :key="item.routeName"
          :to="{ name: item.routeName }"
          class="hover:bg-muted flex h-12 items-center gap-3 rounded-[10px] px-3 text-[15px] font-medium"
          @click="moreOpen = false"
        >
          <component :is="item.icon" class="text-muted-foreground size-5" aria-hidden="true" />
          {{ item.label }}
        </RouterLink>
        <button
          type="button"
          class="hover:bg-muted text-expense-ink flex h-12 items-center gap-3 rounded-[10px] px-3 text-[15px] font-medium"
          @click="signOut"
        >
          <LogOut class="size-5" aria-hidden="true" />
          Sair
        </button>
      </div>
    </SheetContent>
  </Sheet>
</template>
