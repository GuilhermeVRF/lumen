<script setup lang="ts">
withDefaults(defineProps<{ size?: number; withWordmark?: boolean }>(), {
  size: 32,
  withWordmark: true,
})
</script>

<template>
  <span class="inline-flex items-center gap-2.5">
    <svg
      :width="size"
      :height="size"
      viewBox="0 0 48 48"
      :aria-hidden="withWordmark"
      :aria-label="withWordmark ? undefined : 'Lumen'"
      :role="withWordmark ? undefined : 'img'"
    >
      <!-- Lighter tile in dark mode so the symbol doesn't dissolve into the sidebar. -->
      <rect width="48" height="48" rx="12" class="fill-[#1C1917] dark:fill-[#292524]" />
      <path
        d="M16 12v19a5 5 0 0 0 5 5h13"
        fill="none"
        stroke="#FAFAF9"
        stroke-width="5"
        stroke-linecap="round"
      />
      <circle cx="33" cy="15.5" r="5" fill="#F5A524" />
    </svg>
    <span
      v-if="withWordmark"
      class="font-heading font-bold tracking-[-0.04em]"
      :style="{ fontSize: `${size * 0.75}px` }"
    >
      lumen
    </span>
  </span>
</template>
