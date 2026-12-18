'use client'

import { useState } from 'react'
import {
  Plus, Activity, AlertTriangle, Database, HardDrive,
  Search, Settings, Zap, Clock, Brain, Plug, BookOpen,
  ChevronDown, ChevronRight, Menu, X
} from 'lucide-react'
import { clsx } from 'clsx'
import { useTaskStore } from '@/stores/useTaskStore'

interface NavItem {
  id: string
  label: string
  icon: React.ReactNode
  badge?: number
  children?: NavItem[]
}

const NAV_SECTIONS: { title: string; items: NavItem[] }[] = [
  {
    title: 'Tasks',
    items: [
      { id: 'new', label: 'New Task', icon: <Plus className="w-4 h-4" /> },
      { id: 'active', label: 'Active Tasks', icon: <Activity className="w-4 h-4" />, badge: 0 },
      { id: 'failed', label: 'Failed Tasks', icon: <AlertTriangle className="w-4 h-4" />, badge: 0 },
    ],
  },
  {
    title: 'Library',
    items: [
      { id: 'memory', label: 'Memory', icon: <Brain className="w-4 h-4" /> },
      { id: 'workflows', label: 'Workflows', icon: <Database className="w-4 h-4" /> },
      { id: 'schedule', label: 'Scheduled', icon: <Clock className="w-4 h-4" /> },
      { id: 'integrations', label: 'Integrations', icon: <Plug className="w-4 h-4" /> },
      { id: 'performance', label: 'Performance', icon: <Zap className="w-4 h-4" /> },
    ],
  },
]

export function LeftSidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: (open: boolean) => void }) {
  const [expandedItems, setExpandedItems] = useState<Set<string>>(new Set(['tasks']))
  const { activeTaskIds, workflows } = useTaskStore()

  const toggleItem = (id: string) => {
    setExpandedItems((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  return (
    <div className="flex flex-col h-full p-2 overflow-y-auto">
      {/* Logo / Header */}
      <div className={clsx('flex items-center gap-2 px-2 py-3 transition-all', collapsed && 'justify-center')}>
        <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center">
          <span className="text-primary-foreground font-bold text-lg">V</span>
        </div>
        {!collapsed && (
          <span className="font-semibold text-lg text-foreground">VYOM</span>
        )}
      </div>

      {!collapsed && <div className="h-px bg-border my-2" />}

      {/* Navigation Sections */}
      <nav className="flex-1 space-y-4" aria-label="Main navigation">
        {NAV_SECTIONS.map((section) => (
          <div key={section.title} className="space-y-1">
            {!collapsed && (
              <h3 className="px-2 text-xs font-medium text-muted-foreground uppercase tracking-wider mb-1">
                {section.title}
              </h3>
            )}
            {section.items.map((item) => (
              <NavItemComponent
                key={item.id}
                item={item}
                collapsed={collapsed}
                isExpanded={expandedItems.has(item.id)}
                onToggle={toggleItem}
                badge={item.id === 'active' ? activeTaskIds.length : item.id === 'failed' ? 0 : item.badge}
              />
            ))}
          </div>
        ))}

        {/* History / Recent Tasks */}
        {!collapsed && (
          <div className="space-y-1 pt-4 border-t border-border">
            <h3 className="px-2 text-xs font-medium text-muted-foreground uppercase tracking-wider mb-1">
              Recent Tasks
            </h3>
            <div className="px-2 text-sm text-muted-foreground">
              No recent tasks
            </div>
          </div>
        )}
      </nav>

      {/* Footer */}
      <div className="border-t border-border p-2 space-y-2">
        {!collapsed && (
          <>
            <button
              className={clsx('w-full flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors',
                'hover:bg-accent text-foreground')}
            >
              <BookOpen className="w-4 h-4" />
              <span>Documentation</span>
            </button>
            <button
              className={clsx('w-full flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors',
                'hover:bg-accent text-foreground')}
            >
              <Settings className="w-4 h-4" />
              <span>Settings</span>
            </button>
          </>
        )}

        {collapsed && (
          <div className="flex flex-col gap-2">
            <button
              onClick={() => onToggle(true)}
              className="p-2 rounded-lg hover:bg-accent transition-colors"
              aria-label="Expand sidebar"
            >
              <Menu className="w-5 h-5 mx-auto text-foreground" />
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

function NavItemComponent({
  item,
  collapsed,
  isExpanded,
  onToggle,
  badge,
}: {
  item: {
    id: string
    label: string
    icon: React.ReactNode
    badge?: number
  }
  collapsed: boolean
  isExpanded: boolean
  onToggle: (id: string) => void
  badge?: number
}) {
  const [hovered, setHovered] = useState(false)

  if (collapsed) {
    return (
      <button
        className="relative flex items-center justify-center w-10 h-10 rounded-lg transition-colors hover:bg-accent"
        onMouseEnter={() => setHovered(true)}
        onMouseLeave={() => setHovered(false)}
        title={item.label}
      >
        <span className="text-foreground">{item.icon}</span>
        {badge && badge > 0 && (
          <span className="absolute -top-1 -right-1 w-5 h-5 bg-destructive text-destructive-foreground text-xs rounded-full flex items-center justify-center">
            {badge > 9 ? '9+' : badge}
          </span>
        )}
        {hovered && !collapsed && (
          <div className="absolute left-10 top-0 bg-popover border border-border rounded-lg px-3 py-1 shadow-lg text-sm text-foreground whitespace-nowrap z-10">
            {item.label}
          </div>
        )}
      </button>
    )
  }

  return (
    <div className="group">
      <button
        onClick={() => onToggle(item.id)}
        className={clsx(
          'w-full flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors',
          'hover:bg-accent text-foreground justify-between'
        )}
      >
        <span className="flex items-center gap-2">
          <span className="text-foreground">{item.icon}</span>
          <span className="flex-1 text-left">{item.label}</span>
        </span>
        <div className="flex items-center gap-2">
          {badge && badge > 0 && (
            <span className="w-5 h-5 bg-primary text-primary-foreground text-xs rounded-full flex items-center justify-center">
              {badge > 9 ? '9+' : badge}
            </span>
          )}
          <ChevronDown className={clsx('w-4 h-4 text-muted-foreground transition-transform', isExpanded && 'rotate-180')} />
        </div>
      </button>
    </div>
  )
}