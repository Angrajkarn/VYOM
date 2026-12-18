'use client'

import { useState, useMemo } from 'react'
import { Filter, Download, Trash2, ChevronRight, ChevronLeft, X, AlertCircle, CheckCircle, Loader2, Zap } from 'lucide-react'
import { clsx } from 'clsx'

interface LogEntry {
  id: string
  timestamp: number
  level: 'info' | 'success' | 'warning' | 'error' | 'debug'
  message: string
  stepId?: string
  tool?: string
  metadata?: Record<string, any>
}

const mockLogs: LogEntry[] = [
  { id: '1', timestamp: Date.now() - 300000, level: 'info', message: 'Task created: "Research companies then export CSV"', tool: 'system' },
  { id: '2', timestamp: Date.now() - 290000, level: 'info', message: 'Plan generated with 4 steps', tool: 'planner' },
  { id: '3', timestamp: Date.now() - 280000, level: 'info', message: 'Step 0 (research) started', tool: 'research' },
  { id: '4', timestamp: Date.now() - 250000, level: 'success', message: 'Step 0 completed: Found 50 companies', tool: 'research', stepId: 'step_0' },
  { id: '5', timestamp: Date.now() - 240000, level: 'info', message: 'Step 1 (extract) started', tool: 'extract' },
  { id: '6', timestamp: Date.now() - 220000, level: 'success', message: 'Step 1 completed: Extracted 47 records', tool: 'extract', stepId: 'step_1' },
  { id: '7', timestamp: Date.now() - 210000, level: 'info', message: 'Step 2 (deduplicate) started', tool: 'deduplicate' },
  { id: '8', timestamp: Date.now() - 200000, level: 'success', message: 'Step 2 completed: 47 unique records', tool: 'deduplicate', stepId: 'step_2' },
  { id: '9', timestamp: Date.now() - 190000, level: 'info', message: 'Step 3 (export) started', tool: 'file' },
  { id: '10', timestamp: Date.now() - 180000, level: 'success', message: 'Task completed: CSV exported to /workspace/output.csv', tool: 'file', stepId: 'step_3' },
  { id: '11', timestamp: Date.now() - 170000, level: 'info', message: 'Task completed: All steps verified', tool: 'system' },
]

export function ExecutionLogs() {
  const [logs] = useState<LogEntry[]>(mockLogs)
  const [filterLevel, setFilterLevel] = useState<string>('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [autoScroll, setAutoScroll] = useState(true)
  const [expandedId, setExpandedId] = useState<string | null>(null)
  const logEndRef = useRef<HTMLDivElement>(null)

  const filteredLogs = useMemo(() => {
    return logs.filter((log) => {
      const levelMatch = filterLevel === 'all' || log.level === filterLevel
      const searchMatch = !searchQuery || log.message.toLowerCase().includes(searchQuery.toLowerCase())
      return levelMatch && searchMatch
    })
  }, [logs, filterLevel, searchQuery])

  const getLevelColor = (level: string) => {
    switch (level) {
      case 'error': return 'text-red-500'
      case 'warning': return 'text-yellow-500'
      case 'success': return 'text-green-500'
      case 'info': return 'text-blue-500'
      case 'debug': return 'text-gray-500'
      default: return 'text-gray-500'
    }
  }

  const getLevelIcon = (level: string) => {
    switch (level) {
      case 'error': return <AlertCircle className="w-4 h-4" />
      case 'warning': return <Zap className="w-4 h-4" />
      case 'success': return <CheckCircle className="w-4 h-4" />
      case 'info': return <Loader2 className="w-4 h-4" />
      default: return <Loader2 className="w-4 h-4" />
    }
  }

  const formatTime = (timestamp: number) => {
    return new Date(timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit', fractionalSecondDigits: 3 })
  }

  return (
    <div className="flex flex-col h-full bg-background">
      {/* Toolbar */}
      <div className="flex items-center gap-2 p-2 border-b border-border bg-card">
        <div className="flex items-center gap-2">
          <select
            value={filterLevel}
            onChange={(e) => setFilterLevel(e.target.value)}
            className="px-2 py-1 text-sm border border-input bg-background rounded"
          >
            <option value="all">All Levels</option>
            <option value="info">Info</option>
            <option value="success">Success</option>
            <option value="warning">Warning</option>
            <option value="error">Error</option>
            <option value="debug">Debug</option>
          </select>
        </div>

        <div className="relative flex-1 max-w-xs">
          <Search className="absolute left-2 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search logs..."
            className="w-full pl-8 pr-2 py-1.5 text-sm border border-input bg-background rounded"
          />
        </div>

        <div className="flex items-center gap-2">
          <label className="flex items-center gap-1 text-sm text-muted-foreground">
            <input
              type="checkbox"
              checked={autoScroll}
              onChange={(e) => setAutoScroll(e.target.checked)}
              className="rounded border-input"
            />
            Auto-scroll
          </label>
          <button className="p-1.5 rounded hover:bg-accent transition-colors" title="Clear logs">
            <Trash2 className="w-4 h-4" />
          </button>
          <button className="p-1.5 rounded hover:bg-accent transition-colors" title="Download logs">
            <Download className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Log Entries */}
      <div className="flex-1 overflow-y-auto p-2 space-y-1" ref={logEndRef}>
        {filteredLogs.map((log) => (
          <LogEntry
            key={log.id}
            log={log}
            isExpanded={expandedId === log.id}
            onToggle={() => setExpandedId(expandedId === log.id ? null : log.id)}
            getLevelColor={getLevelColor}
            getLevelIcon={getLevelIcon}
            formatTime={formatTime}
          />
        ))}
        {filteredLogs.length === 0 && (
          <div className="flex items-center justify-center h-32 text-muted-foreground">
            No logs match current filters
          </div>
        )}

        <div ref={logEndRef} />
      </div>
    </div>
  )
}

function LogEntry({
  log,
  isExpanded,
  onToggle,
  getLevelColor,
  getLevelIcon,
  formatTime,
}: {
  log: any
  isExpanded: boolean
  onToggle: () => void
  getLevelColor: (level: string) => string
  getLevelIcon: (level: string) => React.ReactNode
  formatTime: (timestamp: number) => string
}) {
  return (
    <div className="border border-border rounded-lg bg-card overflow-hidden">
      <button
        onClick={onToggle}
        className="w-full flex items-start gap-3 p-3 hover:bg-accent/50 transition-colors text-left"
      >
        <div className={clsx('flex-shrink-0 mt-0.5', getLevelColor(log.level))}>
          {getLevelIcon(log.level)}
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-sm font-mono text-muted-foreground">{formatTime(log.timestamp)}</span>
            <span className={clsx('px-1.5 py-0.5 text-xs rounded', `bg-${log.level === 'error' ? 'red' : log.level === 'warning' ? 'yellow' : log.level === 'success' ? 'green' : 'blue'}-500/10 text-${log.level === 'error' ? 'red' : log.level === 'warning' ? 'yellow' : log.level === 'success' ? 'green' : 'blue'}-500`)}>
              {log.level.toUpperCase()}
            </span>
            {log.tool && (
              <span className="px-1.5 py-0.5 text-xs rounded bg-muted text-muted-foreground">
                {log.tool}
              </span>
            )}
            {log.stepId && (
              <span className="px-1.5 py-0.5 text-xs rounded bg-primary/10 text-primary">
                {log.stepId}
              </span>
            )}
          </div>
          <p className="text-sm text-foreground mt-1 break-all">{log.message}</p>
        </div>
        <ChevronRight className={clsx('w-4 h-4 text-muted-foreground flex-shrink-0', isExpanded && 'rotate-90')} />
      </button>

      {isExpanded && (
        <div className="border-t border-border bg-muted/30 p-3 text-xs font-mono text-muted-foreground">
          <pre className="break-all">{JSON.stringify(log.metadata || {}, null, 2)}</pre>
        </div>
      )}
    </div>
  )
}