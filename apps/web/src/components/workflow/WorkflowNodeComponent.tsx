'use client'

import { useMemo } from 'react'
import { Handle, Position, NodeProps } from 'reactflow'
import {
  Zap, GitBranch, Clock, Database, Globe, Mail, FileText,
  Settings, Play, Trash2, ChevronDown, ChevronRight,
  CheckCircle, AlertCircle, Loader2, Zap as ZapIcon
} from 'lucide-react'
import { clsx } from 'clsx'

interface WorkflowNodeData {
  label: string
  toolName?: string
  triggerType?: string
  config?: Record<string, any>
  inputs?: Record<string, any>
  outputs?: Record<string, any>
  expression?: string
  trueLabel?: string
  falseLabel?: string
  iterateOver?: string
  itemVariable?: string
  maxIterations?: number
  name?: string
  value?: any
  scope?: string
  script?: string
  channel?: string
  template?: string
  recipients?: string[]
  [key: string]: any
}

const NODE_STYLES: Record<string, {bg: string, border: string, icon: any, color: string}> = {
  trigger: { bg: 'bg-orange-500/10', border: 'border-orange-500/30', icon: Globe, color: 'text-orange-500' },
  tool: { bg: 'bg-green-500/10', border: 'border-green-500/30', icon: Zap, color: 'text-green-500' },
  condition: { bg: 'bg-blue-500/10', border: 'border-blue-500/30', icon: GitBranch, color: 'text-blue-500' },
  loop: { bg: 'bg-yellow-500/10', border: 'border-yellow-500/30', icon: Clock, color: 'text-yellow-500' },
  variable: { bg: 'bg-purple-500/10', border: 'border-purple-500/30', icon: Database, color: 'text-purple-500' },
  transform: { bg: 'bg-pink-500/10', border: 'border-pink-500/30', icon: FileText, color: 'text-pink-500' },
  notification: { bg: 'bg-indigo-500/10', border: 'border-indigo-500/30', icon: Mail, color: 'text-indigo-500' },
}

export function WorkflowNodeComponent({ data, selected, id, type }: NodeProps<WorkflowNodeData>) {
  const style = useMemo(() => NODE_STYLES[type] || NODE_STYLES.tool, [type])
  const Icon = style.icon

  return (
    <div
      className={clsx(
        'relative min-w-[200px] max-w-[280px] rounded-lg p-3 transition-all',
        'bg-card border-2',
        style.bg,
        style.border,
        selected && 'ring-2 ring-primary ring-offset-2 ring-offset-card'
      )}
      style={{ backgroundColor: 'var(--card)' }}
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <Icon className={clsx('w-4 h-4', style.color)} />
          <span className="font-medium text-sm truncate">{data.label || type}</span>
        </div>
        <div className="flex items-center gap-1">
          <Handle type="target" position={Position.Left} className="w-2 h-2 bg-primary/50" />
        </div>
      </div>

      {/* Type-specific content */}
      <div className="space-y-2 text-xs">
        {type === 'trigger' && (
          <div className="flex items-center gap-2 px-2 py-1 bg-muted/50 rounded">
            <span className="text-muted-foreground text-xs">Type:</span>
            <select
              value={data.triggerType || 'manual'}
              onChange={(e) => console.log('update trigger', e.target.value)}
              className="text-xs px-2 py-1 bg-background border border-input rounded"
            >
              <option value="manual">Manual</option>
              <option value="schedule">Schedule</option>
              <option value="webhook">Webhook</option>
              <option value="event">Event</option>
            </select>
          </div>
        )}

        {type === 'tool' && (
          <div className="space-y-1">
            <div className="flex items-center gap-2 px-2 py-1 bg-muted/50 rounded">
              <span className="text-muted-foreground text-xs">Tool:</span>
              <select
                value={data.toolName || ''}
                onChange={(e) => console.log('update tool', e.target.value)}
                className="text-xs px-2 py-1 bg-background border border-input rounded flex-1"
              >
                <option value="">Select tool...</option>
                <option value="count">Count</option>
                <option value="deduplicate">Deduplicate</option>
                <option value="sort">Sort</option>
                <option value="keywords">Keywords</option>
                <option value="research">Research</option>
                <option value="snapshot">Snapshot</option>
                <option value="extract">Extract</option>
              </select>
            </div>
            {data.toolName && (
              <div className="px-2 py-1 bg-muted/50 rounded">
                <span className="text-muted-foreground">Config:</span>
                <pre className="text-[10px] mt-1">{JSON.stringify(data.config || {}, null, 2)}</pre>
              </div>
            )}
          </div>
        )}

        {type === 'condition' && (
          <div className="space-y-1">
            <div className="px-2 py-1 bg-muted/50 rounded">
              <span className="text-muted-foreground">Expression:</span>
              <input
                type="text"
                value={data.expression || ''}
                onChange={(e) => console.log('update condition', e.target.value)}
                placeholder="e.g., $.value > 10"
                className="w-full text-xs px-2 py-1 bg-background border border-input rounded mt-1"
              />
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={data.trueLabel || 'Yes'}
                placeholder="True"
                className="flex-1 text-xs px-2 py-1 bg-background border border-input rounded"
              />
              <input
                type="text"
                value={data.falseLabel || 'No'}
                placeholder="No"
                className="flex-1 text-xs px-2 py-1 bg-background border border-input rounded"
              />
            </div>
          </div>
        )}

        {type === 'loop' && (
          <div className="space-y-1">
            <input
              type="text"
              value={data.iterateOver || ''}
              placeholder="Array variable (e.g., $.items)"
              className="w-full text-xs px-2 py-1 bg-background border border-input rounded"
            />
            <div className="flex gap-2">
              <input
                type="text"
                value={data.itemVariable || 'item'}
                placeholder="Item variable"
                className="flex-1 text-xs px-2 py-1 bg-background border border-input rounded"
              />
              <input
                type="number"
                value={data.maxIterations || 100}
                placeholder="Max"
                className="w-20 text-xs px-2 py-1 bg-background border border-input rounded"
              />
            </div>
          </div>
        )}

        {type === 'variable' && (
          <div className="space-y-1">
            <input
              type="text"
              value={data.name || ''}
              placeholder="Variable name"
              className="w-full text-xs px-2 py-1 bg-background border border-input rounded"
            />
            <textarea
              value={JSON.stringify(data.value || '', null, 2)}
              placeholder="Value (JSON)"
              className="w-full text-xs px-2 py-1 bg-background border border-input rounded font-mono"
              rows={3}
            />
            <select
              value={data.scope || 'workflow'}
              className="w-full text-xs px-2 py-1 bg-background border border-input rounded"
            >
              <option value="workflow">Workflow</option>
              <option value="global">Global</option>
              <option value="local">Local</option>
            </select>
          </div>
        )}

        {type === 'transform' && (
          <div className="space-y-1">
            <textarea
              value={data.script || ''}
              placeholder="JavaScript transform script"
              className="w-full text-xs px-2 py-1 bg-background border border-input rounded font-mono"
              rows={4}
            />
          </div>
        )}

        {type === 'notification' && (
          <div className="space-y-1">
            <select
              value={data.channel || 'email'}
              className="w-full text-xs px-2 py-1 bg-background border border-input rounded"
            >
              <option value="email">Email</option>
              <option value="slack">Slack</option>
              <option value="webhook">Webhook</option>
            </select>
            <input
              type="text"
              value={data.template || ''}
              placeholder="Template"
              className="w-full text-xs px-2 py-1 bg-background border border-input rounded"
            />
            <input
              type="text"
              value={data.recipients?.join(', ') || ''}
              placeholder="Recipients (comma-separated)"
              className="w-full text-xs px-2 py-1 bg-background border border-input rounded"
            />
          </div>
        )}

        {/* Output handle */}
        <Handle type="source" position={Position.Right} className="w-2 h-2 bg-primary/50" />
      </div>

      {/* Status indicator */}
      {false && ( // Would be connected to execution state
        <div className="absolute -top-1 -right-1 flex gap-1">
          <span className="w-2 h-2 rounded-full bg-green-500" title="Completed" />
        </div>
      )}
    </div>
  )
}