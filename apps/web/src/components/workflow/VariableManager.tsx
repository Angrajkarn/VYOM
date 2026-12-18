'use client'

import { useState, useMemo } from 'react'
import { Plus, Trash2, Edit2, Copy, ChevronDown, ChevronRight, Globe, Database, Lock } from 'lucide-react'
import { clsx } from 'clsx'

interface Variable {
  name: string
  value: any
  scope: 'workflow' | 'global' | 'local'
  type: 'string' | 'number' | 'boolean' | 'object' | 'array'
  description?: string
}

export function VariableManager({ variables, onChange }: { variables: Record<string, any>; onChange: (vars: Record<string, any>) => void }) {
  const [expandedScopes, setExpandedScopes] = useState<Set<string>>(new Set(['workflow', 'global']))
  const [searchQuery, setSearchQuery] = useState('')
  const [editingVariable, setEditingVariable] = useState<string | null>(null)
  const [editValue, setEditValue] = useState('')
  const [showAddModal, setShowAddModal] = useState(false)
  const [newVar, setNewVar] = useState({ name: '', value: '', scope: 'workflow', type: 'string', description: '' })

  const varsByScope = useMemo(() => {
    const scoped: Record<string, Variable[]> = { workflow: [], global: [], local: [] }
    Object.entries(variables).forEach(([name, value]) => {
      const varData: Variable = typeof value === 'object' && value !== null && 'scope' in value
        ? value as Variable
        : { name, value, scope: 'workflow', type: typeof value as any }
      scoped[varData.scope].push(varData)
    })
    return scoped
  }, [variables])

  const filteredVars = useMemo(() => {
    const result: Record<string, Variable[]> = {}
    Object.entries(varsByScope).forEach(([scope, vars]) => {
      result[scope] = vars.filter(v =>
        v.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        JSON.stringify(v.value).toLowerCase().includes(searchQuery.toLowerCase())
      )
    })
    return result
  }, [varsByScope, searchQuery])

  const addVariable = (variable: Variable) => {
    const newVars = { ...variables, [variable.name]: variable }
    onChange(newVars)
    setShowAddModal(false)
    setNewVar({ name: '', value: '', scope: 'workflow', type: 'string', description: '' })
  }

  const updateVariable = (name: string, updates: Partial<Variable>) => {
    const newVars = { ...variables, [name]: { ...variables[name], ...updates } }
    onChange(newVars)
  }

  const deleteVariable = (name: string) => {
    const newVars = { ...variables }
    delete newVars[name]
    onChange(newVars)
  }

  const startEdit = (name: string) => {
    setEditingVariable(name)
    setEditValue(JSON.stringify(variables[name]?.value ?? '', null, 2))
  }

  const saveEdit = () => {
    if (editingVariable) {
      try {
        const parsed = JSON.parse(editValue)
        updateVariable(editingVariable, { value: parsed })
        setEditingVariable(null)
      } catch {
        alert('Invalid JSON')
      }
    }
  }

  const toggleScope = (scope: string) => {
    setExpandedScopes(prev => {
      const next = new Set(prev)
      if (next.has(scope)) next.delete(scope)
      else next.add(scope)
      return next
    })
  }

  return (
    <div className="flex flex-col h-full bg-background">
      {/* Header */}
      <div className="flex items-center justify-between p-3 border-b border-border bg-card">
        <h3 className="font-semibold">Variables</h3>
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Filter..."
            className="px-2 py-1 text-sm border border-input bg-background rounded w-40"
          />
          <button
            onClick={() => setShowAddModal(true)}
            className="p-2 rounded hover:bg-accent transition-colors"
            title="Add Variable"
          >
            <Plus className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Variable List */}
      <div className="flex-1 overflow-y-auto p-2 space-y-2">
        {(['workflow', 'global', 'local'] as const).map((scope) => {
          const vars = filteredVars[scope] || []
          const isExpanded = expandedScopes.has(scope)

          if (vars.length === 0 && searchQuery) return null

          return (
            <div key={scope} className="space-y-1">
              <button
                onClick={() => toggleScope(scope)}
                className={clsx(
                  'w-full flex items-center justify-between px-2 py-1.5 text-sm font-medium text-muted-foreground hover:text-foreground',
                  'rounded transition-colors'
                )}
              >
                <div className="flex items-center gap-2">
                  <ChevronRight className={clsx('w-4 h-4 transition-transform', isExpanded && 'rotate-90')} />
                  <span className="capitalize">{scope}</span>
                  <span className="px-1.5 py-0.5 text-xs rounded bg-muted text-muted-foreground">{vars.length}</span>
                </div>
              </button>

              {isExpanded && (
                <div className="space-y-1 ml-2">
                  {vars.map((v) => (
                    <VariableRow
                      key={v.name}
                      variable={v}
                      isEditing={editingVariable === v.name}
                      editValue={editValue}
                      onEdit={(val) => setEditValue(val)}
                      onStartEdit={() => startEdit(v.name)}
                      onSaveEdit={saveEdit}
                      onCancelEdit={() => setEditingVariable(null)}
                      onDelete={() => deleteVariable(v.name)}
                      onToggleScope={() => updateVariable(v.name, { scope: v.scope === 'workflow' ? 'global' : 'workflow' })}
                    />
                  ))}
                </div>
              )}
            </div>
          )
        })}
      </div>

      {/* Add Variable Modal */}
      {showAddModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-card rounded-lg p-6 w-full max-w-md space-y-4">
            <h3 className="font-semibold">Add Variable</h3>
            <div className="space-y-3">
              <div>
                <label className="block text-sm font-medium mb-1">Name</label>
                <input
                  type="text"
                  value={newVar.name}
                  onChange={(e) => setNewVar({ ...newVar, name: e.target.value })}
                  className="w-full px-3 py-2 border border-input bg-background rounded"
                  placeholder="variable_name"
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Value (JSON)</label>
                <textarea
                  value={newVar.value}
                  onChange={(e) => setNewVar({ ...newVar, value: e.target.value })}
                  className="w-full px-3 py-2 border border-input bg-background rounded font-mono text-sm"
                  rows={3}
                  placeholder='{"key": "value"}'
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Scope</label>
                <select
                  value={newVar.scope}
                  onChange={(e) => setNewVar({ ...newVar, scope: e.target.value as any })}
                  className="w-full px-3 py-2 border border-input bg-background rounded"
                >
                  <option value="workflow">Workflow</option>
                  <option value="global">Global</option>
                  <option value="local">Local</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Type</label>
                <select
                  value={newVar.type}
                  onChange={(e) => setNewVar({ ...newVar, type: e.target.value as any })}
                  className="w-full px-3 py-2 border border-input bg-background rounded"
                >
                  <option value="string">String</option>
                  <option value="number">Number</option>
                  <option value="boolean">Boolean</option>
                  <option value="object">Object</option>
                  <option value="array">Array</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Description</label>
                <input
                  type="text"
                  value={newVar.description}
                  onChange={(e) => setNewVar({ ...newVar, description: e.target.value })}
                  className="w-full px-3 py-2 border border-input bg-background rounded"
                  placeholder="Optional description"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-4">
              <button onClick={() => setShowAddModal(false)} className="px-4 py-2 border border-input bg-background rounded hover:bg-accent">
                Cancel
              </button>
              <button
                onClick={() => {
                  if (newVar.name) {
                    addVariable(newVar)
                  }
                }}
                className="px-4 py-2 bg-primary text-primary-foreground rounded hover:bg-primary/90"
                disabled={!newVar.name}
              >
                Add
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function VariableRow({
  variable,
  isEditing,
  editValue,
  onEdit,
  onStartEdit,
  onSaveEdit,
  onCancelEdit,
  onDelete,
  onToggleScope,
}: {
  variable: Variable
  isEditing: boolean
  editValue: string
  onEdit: (val: string) => void
  onStartEdit: () => void
  onSaveEdit: () => void
  onCancelEdit: () => void
  onDelete: () => void
  onToggleScope: () => void
}) {
  const scopeIcons = { workflow: Database, global: Globe, local: Lock }

  if (isEditing) {
    return (
      <div className="flex items-center gap-2 p-2 bg-muted/50 rounded border border-primary">
        <textarea
          value={editValue}
          onChange={(e) => onEdit(e.target.value)}
          className="flex-1 px-2 py-1 text-xs border border-input bg-background rounded font-mono"
          rows={3}
          onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), onSaveEdit())}
          onBlur={onCancelEdit}
          autoFocus
        />
        <div className="flex gap-1">
          <button onClick={onSaveEdit} className="px-2 py-1 text-xs bg-green-500/10 text-green-500 rounded hover:bg-green-500/20">Save</button>
          <button onClick={onCancelEdit} className="px-2 py-1 text-xs border border-input rounded hover:bg-accent">Cancel</button>
        </div>
      </div>
    )
  }

  const ScopeIcon = scopeIcons[variable.scope] || Database

  return (
    <div className="flex items-center gap-2 p-2 rounded border border-border bg-card hover:bg-accent/50 transition-colors">
      <ScopeIcon className="w-4 h-4 text-muted-foreground" />
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="font-mono text-sm font-medium truncate">{variable.name}</span>
          <span className="px-1.5 py-0.5 text-xs rounded bg-muted text-muted-foreground">{variable.scope}</span>
          <span className="px-1.5 py-0.5 text-xs rounded bg-muted/50 text-muted-foreground">{variable.type}</span>
        </div>
        <div className="text-xs text-muted-foreground truncate flex-1">
          {typeof variable.value === 'object' ? JSON.stringify(variable.value).slice(0, 50) + '...' : String(variable.value).slice(0, 50)}
        </div>
      </div>
      <div className="flex items-center gap-1">
        <button onClick={onStartEdit} className="p-1.5 rounded hover:bg-accent transition-colors" title="Edit">
          <Edit2 className="w-4 h-4" />
        </button>
        <button onClick={onToggleScope} className="p-1.5 rounded hover:bg-accent transition-colors" title="Toggle Scope">
          <Globe className="w-4 h-4" />
        </button>
        <button onClick={onDelete} className="p-1.5 rounded hover:bg-red-500/10 text-red-500 hover:bg-red-500/20 transition-colors" title="Delete">
          <Trash2 className="w-4 h-4" />
        </button>
      </div>
    </div>
  )
}