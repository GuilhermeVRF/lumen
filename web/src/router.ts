import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

import { fetchMe, ME_QUERY_KEY } from '@/api/auth'
import { ApiError } from '@/api/client'
import { queryClient, setUnauthorizedHandler } from '@/lib/queryClient'

declare module 'vue-router' {
  interface RouteMeta {
    title?: string
    /** Reachable without a session (only the login page). */
    public?: boolean
  }
}

const placeholder = () => import('@/views/PlaceholderView.vue')

const appRoutes: RouteRecordRaw[] = [
  {
    path: '',
    name: 'overview',
    component: () => import('@/views/OverviewView.vue'),
    meta: { title: 'Visão geral' },
  },
  {
    path: 'transacoes',
    name: 'transactions',
    component: () => import('@/views/TransactionsView.vue'),
    meta: { title: 'Transações' },
  },
  {
    path: 'contas',
    name: 'accounts',
    component: () => import('@/views/AccountsView.vue'),
    meta: { title: 'Contas' },
  },
  {
    path: 'planejamento',
    name: 'planning',
    component: () => import('@/views/PlanningView.vue'),
    meta: { title: 'Planejamento' },
  },
  {
    path: 'categorias',
    name: 'categories',
    component: () => import('@/views/CategoriesView.vue'),
    meta: { title: 'Categorias e regras' },
  },
  {
    path: 'relatorios',
    name: 'reports',
    component: () => import('@/views/ReportsView.vue'),
    meta: { title: 'Relatórios' },
  },
  {
    path: 'configuracoes',
    name: 'settings',
    component: placeholder,
    meta: { title: 'Configurações' },
  },
]

if (import.meta.env.DEV) {
  appRoutes.push({
    path: 'styleguide',
    name: 'styleguide',
    component: () => import('@/views/StyleguideView.vue'),
    meta: { title: 'Styleguide' },
  })
}

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/entrar',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { title: 'Entrar', public: true },
    },
    { path: '/', component: () => import('@/layout/AppShell.vue'), children: appRoutes },
    { path: '/:pathMatch(.*)*', redirect: { name: 'overview' } },
  ],
})

router.beforeEach(async (to) => {
  if (to.meta.public) return true
  try {
    await queryClient.ensureQueryData({ queryKey: ME_QUERY_KEY, queryFn: fetchMe })
    return true
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return { name: 'login', query: { redirect: to.fullPath } }
    }
    // API down or unreachable: let the page render and show its own error state.
    return true
  }
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · Lumen` : 'Lumen'
})

setUnauthorizedHandler(() => {
  queryClient.removeQueries({ queryKey: ME_QUERY_KEY })
  const current = router.currentRoute.value
  if (!current.meta.public) {
    void router.push({ name: 'login', query: { redirect: current.fullPath } })
  }
})
