import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

declare module 'vue-router' {
  interface RouteMeta {
    title?: string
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
    component: placeholder,
    meta: { title: 'Transações' },
  },
  { path: 'contas', name: 'accounts', component: placeholder, meta: { title: 'Contas' } },
  {
    path: 'planejamento',
    name: 'planning',
    component: placeholder,
    meta: { title: 'Planejamento' },
  },
  {
    path: 'categorias',
    name: 'categories',
    component: placeholder,
    meta: { title: 'Categorias e regras' },
  },
  { path: 'relatorios', name: 'reports', component: placeholder, meta: { title: 'Relatórios' } },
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
    { path: '/', component: () => import('@/layout/AppShell.vue'), children: appRoutes },
    { path: '/:pathMatch(.*)*', redirect: { name: 'overview' } },
  ],
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · Lumen` : 'Lumen'
})
