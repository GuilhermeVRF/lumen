import { createSharedComposable, useColorMode } from '@vueuse/core'
import { computed } from 'vue'

export type ThemePreference = 'light' | 'dark' | 'auto'

export const THEME_STORAGE_KEY = 'lumen-theme'

/** App-wide theme state: the stored preference plus the resolved light/dark mode. */
export const useTheme = createSharedComposable(() => {
  const mode = useColorMode({ storageKey: THEME_STORAGE_KEY, initialValue: 'auto' })

  const isDark = computed(() => mode.state.value === 'dark')

  function toggle(): void {
    mode.store.value = isDark.value ? 'light' : 'dark'
  }

  return { preference: mode.store, isDark, toggle }
})
