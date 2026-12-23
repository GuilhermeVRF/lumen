<script setup lang="ts">
import AppSidebar from '@/layout/AppSidebar.vue'
import BottomNav from '@/layout/BottomNav.vue'
</script>

<template>
  <div class="flex min-h-svh">
    <AppSidebar />
    <main class="flex min-w-0 flex-1 flex-col gap-6 px-4 pt-5 pb-28 md:px-10 md:pt-7 md:pb-12">
      <RouterView />
    </main>
    <BottomNav />
  </div>
</template>
