import {
  ArrowLeftRight,
  CalendarDays,
  ChartColumn,
  Landmark,
  LayoutDashboard,
  SlidersHorizontal,
  Tag,
} from '@lucide/vue'
import type { Component } from 'vue'

export interface NavItem {
  routeName: string
  label: string
  /** Shorter label for the mobile bottom bar. */
  shortLabel: string
  icon: Component
  /** Shown directly in the mobile bottom bar; the rest go under "Mais". */
  mobilePrimary: boolean
}

export const MAIN_NAV: NavItem[] = [
  {
    routeName: 'overview',
    label: 'Visão geral',
    shortLabel: 'Início',
    icon: LayoutDashboard,
    mobilePrimary: true,
  },
  {
    routeName: 'transactions',
    label: 'Transações',
    shortLabel: 'Transações',
    icon: ArrowLeftRight,
    mobilePrimary: true,
  },
  {
    routeName: 'accounts',
    label: 'Contas',
    shortLabel: 'Contas',
    icon: Landmark,
    mobilePrimary: true,
  },
  {
    routeName: 'planning',
    label: 'Planejamento',
    shortLabel: 'Planejar',
    icon: CalendarDays,
    mobilePrimary: true,
  },
  {
    routeName: 'categories',
    label: 'Categorias',
    shortLabel: 'Categorias',
    icon: Tag,
    mobilePrimary: false,
  },
  {
    routeName: 'reports',
    label: 'Relatórios',
    shortLabel: 'Relatórios',
    icon: ChartColumn,
    mobilePrimary: false,
  },
]

export const SETTINGS_NAV: NavItem = {
  routeName: 'settings',
  label: 'Configurações',
  shortLabel: 'Configurações',
  icon: SlidersHorizontal,
  mobilePrimary: false,
}
