'use client'

import { useState } from 'react'
import {
  Zap, GitBranch, Clock, Database, Globe, Mail, FileText,
  Plus, ChevronDown, ChevronRight, Settings, Search
} from 'lucide-react'
import { clsx } from 'clsx'

interface NavItem {
  id: string
  label: string
  icon: React.ReactNode
  type: string
}

const NODE_CATEGORIES = [
  {
    title: 'Triggers',
    items: [
      { id: 'trigger-manual', label: 'Manual', icon: <Globe className="w-4 h-4" />, type: 'trigger' },
      { id: 'trigger-schedule', label: 'Schedule', icon: <Clock className="w-4 h-4" />, type: 'trigger' },
      { id: 'trigger-webhook', label: 'Webhook', icon: <Globe className="w-4 h-4" />, type: 'trigger' },
      { id: 'trigger-event', label: 'Event', icon: <Zap className="w-4 h-4" />, type: 'trigger' },
    ],
  },
  {
    title: 'Tools',
    items: [
      { id: 'tool-count', label: 'Count', icon: <Zap className="w-4 h-4" />, type: 'tool' },
      { id: 'tool-deduplicate', label: 'Deduplicate', icon: <Zap className="w-4 h-4" />, type: 'tool' },
      { id: 'tool-sort', label: 'Sort', icon: <Zap className="w-4 h-4" />, type: 'tool' },
      { id: 'tool-keywords', label: 'Keywords', icon: <Zap className="w-4 h-4" />, type: 'tool' },
      { id: 'tool-research', label: 'Research', icon: <Globe className="w-4 h-4" />, type: 'tool' },
      { id: 'tool-snapshot', label: 'Snapshot', icon: <FileText className="w-4 h-4" />, type: 'tool' },
      { id: 'tool-extract', label: 'Extract', icon: <FileText className="w-4 h-4" />, type: 'tool' },
      { id: 'tool-browser', label: 'Browser Action', icon: <Globe className="w-4 h-4" />, type: 'tool' },
    ],
  },
  {
    title: 'Control Flow',
    items: [
      { id: 'condition', label: 'Condition', icon: <GitBranch className="w-4 h-4" />, type: 'condition' },
      { id: 'loop', label: 'Loop', icon: <Clock className="w-4 h-4" />, type: 'loop' },
      { id: 'parallel', label: 'Parallel', icon: <Zap className="w-4 h-4" />, type: 'tool' },
    ],
  },
  {
    title: 'Data',
    items: [
      { id: 'variable', label: 'Variable', icon: <Database className="w-4 h-4" />, type: 'variable' },
      { id: 'transform', label: 'Transform', icon: <FileText className="w-4 h-4" />, type: 'transform' },
    ],
  },
  {
    title: 'Output',
    items: [
      { id: 'notification', label: 'Notification', icon: <Mail className="w-4 h-4" />, type: 'notification' },
      { id: 'file', label: 'File Output', icon: <FileText className="w-4 h-4" />, type: 'tool' },
    ],
  },
]

export function WorkflowSidebar({
  open,
  onClose,
  onAddNode,
}: {
  open: boolean
  onClose: () => void
  onAddNode: (type: string, position: { x: number; y: number }) => void
}) {
  const [expandedCategories, setExpandedCategories] = useState<Set<string>>(new Set(['Triggers', 'Tools']))
  const [searchQuery, setSearchQuery] = useState('')

  const toggleCategory = (title: string) => {
    setExpandedCategories((prev) => {
      const next = new Set(prev)
      if (next.has(title)) next.delete(title)
      else next.add(title)
      return next
    })
  }

  const handleAddNode = (type: string) => {
    onAddNode(type, { x: 100, y: 100 })
  }

  if (!open) return null

  return (
    <div className="w-64 bg-card border-r border-border flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between p-3 border-b border-border">
        <h3 className="font-semibold">Nodes</h3>
        <button onClick={onClose} className="p-1 rounded hover:bg-accent">
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      {/* Search */}
      <div className="p-3 border-b border-border">
        <div className="relative">
          <Search className="absolute left-2 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search nodes..."
            className="w-full pl-8 pr-2 py-1.5 text-sm border border-input bg-background rounded"
          />
        </div>
      </div>

      {/* Categories */}
      <div className="flex-1 overflow-y-auto p-2 space-y-3">
        {NODE_CATEGORIES.map((category) => {
          const isExpanded = expandedCategories.has(category.title)
          const filteredItems = category.items.filter((item) =>
            item.label.toLowerCase().includes(searchQuery.toLowerCase()) ||
            item.type.toLowerCase().includes(searchQuery.toLowerCase())
          )

          if (filteredItems.length === 0 && searchQuery) return null

          return (
            <div key={category.title} className="space-y-1">
              <button
                onClick={() => toggleCategory(category.title)}
                className={clsx(
                  'w-full flex items-center justify-between px-2 py-1.5 text-sm font-medium text-muted-foreground hover:text-foreground',
                  'rounded transition-colors'
                )}
              >
                <span>{category.title}</span>
                <ChevronRight className={clsx('w-4 h-4 transition-transform', isExpanded && 'rotate-90')} />
              </button>

              {isExpanded && (
                <div className="space-y-1 ml-2">
                  {filteredItems.map((item) => (
                    <button
                      key={item.id}
                      onClick={() => handleAddNode(item.type)}
                      className={clsx(
                        'w-full flex items-center gap-2 px-2 py-1.5 text-sm rounded transition-colors',
                        'hover:bg-accent text-foreground'
                      )}
                    >
                      <span className="text-muted-foreground">{item.icon}</span>
                      <span className="flex-1 text-left">{item.label}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )
        })}
      </div>

      {/* Footer */}
      <div className="p-3 border-t border-border">
        <button
          className="w-full flex items-center gap-2 px-3 py-2 rounded-lg bg-primary text-primary-foreground hover:bg-primary/90 transition-colors"
        >
          <Plus className="w-4 h-4" />
          <span>Add Custom Node</span>
        </button>
      </div>
    </div>
  )
}