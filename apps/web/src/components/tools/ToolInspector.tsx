'use client'

import { useState, useMemo } from 'react'
import { Search, Filter, ChevronRight, ExternalLink, Copy, CheckCircle, AlertCircle } from 'lucide-react'
import { clsx } from 'clsx'

interface ToolManifest {
  name: string
  description: string
  permission: string
  input_schema: Record<string, any>
  output_schema: Record<string, any>
  version: string
  tags: string[]
  requires_approval: boolean
  timeout_seconds: number
  max_retries: number
  deterministic: boolean
  examples: Record<string, any>[]
}

const mockTools: ToolManifest[] = [
  {
    name: 'count',
    description: 'Count words, lines, and characters in text',
    permission: 'compute',
    input_schema: { type: 'object', properties: { text: { type: 'string' } } },
    output_schema: { type: 'object', properties: { words: { type: 'number' }, lines: { type: 'number' }, characters: { type: 'number' } } },
    version: '1.0',
    tags: ['text', 'analysis'],
    requires_approval: false,
    timeout_seconds: 5,
    max_retries: 2,
    deterministic: true,
    examples: [{ text: 'hello world', output: { words: 2, lines: 1, characters: 11 } }],
  },
  {
    name: 'deduplicate',
    description: 'Remove duplicate lines from text',
    permission: 'compute',
    input_schema: { type: 'object', properties: { text: { type: 'string' } } },
    output_schema: { type: 'object', properties: { text: { type: 'string' } } },
    version: '1.0',
    tags: ['text', 'transform'],
    requires_approval: false,
    timeout_seconds: 5,
    max_retries: 2,
    deterministic: true,
    examples: [{ text: 'a\\nb\\na', output: 'a\\nb' }],
  },
  {
    name: 'sort',
    description: 'Sort lines alphabetically',
    permission: 'compute',
    input_schema: { type: 'object', properties: { text: { type: 'string' } } },
    output_schema: { type: 'object', properties: { text: { type: 'string' } } },
    version: '1.0',
    tags: ['text', 'transform'],
    requires_approval: false,
    timeout_seconds: 5,
    max_retries: 2,
    deterministic: true,
    examples: [{ text: 'c\\na\\nb', output: 'a\\nb\\nc' }],
  },
  {
    name: 'keywords',
    description: 'Extract top keywords from text',
    permission: 'compute',
    input_schema: { type: 'object', properties: { text: { type: 'string' } } },
    output_schema: { type: 'object', properties: { keywords: { type: 'array', items: { type: 'object', properties: { word: { type: 'string' }, count: { type: 'number' } } } } } },
    version: '1.0',
    tags: ['text', 'analysis'],
    requires_approval: false,
    timeout_seconds: 5,
    max_retries: 2,
    deterministic: true,
    examples: [],
  },
  {
    name: 'snapshot',
    description: 'Capture page screenshot + accessibility tree',
    permission: 'browser',
    input_schema: { type: 'object', properties: { html: { type: 'string' } } },
    output_schema: { type: 'object', properties: { png: { type: 'string' }, accessibility: { type: 'array' } } },
    version: '1.0',
    tags: ['browser', 'visual'],
    requires_approval: true,
    timeout_seconds: 30,
    max_retries: 2,
    deterministic: false,
    examples: [],
  },
  {
    name: 'research',
    description: 'Research approved URLs and extract structured data',
    permission: 'network',
    input_schema: { type: 'object', properties: { urls: { type: 'array', items: { type: 'string' } } } },
    output_schema: { type: 'object', properties: { results: { type: 'array' } } },
    version: '1.0',
    tags: ['network', 'research'],
    requires_approval: true,
    timeout_seconds: 60,
    max_retries: 2,
    deterministic: false,
    examples: [],
  },
]

export function ToolInspector() {
  const [searchQuery, setSearchQuery] = useState('')
  const [filterPermission, setFilterPermission] = useState('all')
  const [filterDeterministic, setFilterDeterministic] = useState<'all' | 'true' | 'false'>('all')
  const [selectedTool, setSelectedTool] = useState<ToolManifest | null>(null)

  const filteredTools = useMemo(() => {
    return mockTools.filter((tool) => {
      const searchMatch = !searchQuery ||
        tool.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        tool.description.toLowerCase().includes(searchQuery.toLowerCase()) ||
        tool.tags.some(t => t.toLowerCase().includes(searchQuery.toLowerCase()))

      const permissionMatch = filterPermission === 'all' || tool.permission === filterPermission
      const deterministicMatch = filterDeterministic === 'all' ||
        (filterDeterministic === 'true' && tool.deterministic) ||
        (filterDeterministic === 'false' && !tool.deterministic)

      return searchMatch && permissionMatch && deterministicMatch
    })
  }, [searchQuery, filterPermission, filterDeterministic])

  const permissions = ['all', 'compute', 'browser', 'network', 'files', 'desktop', 'terminal', 'system']

  return (
    <div className="flex flex-col h-full bg-background">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center gap-2 p-2 border-b border-border bg-card">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-2 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search tools..."
            className="w-full pl-8 pr-2 py-1.5 text-sm border border-input bg-background rounded"
          />
        </div>

        <select
          value={filterPermission}
          onChange={(e) => setFilterPermission(e.target.value)}
          className="px-2 py-1.5 text-sm border border-input bg-background rounded"
        >
          <option value="all">All Permissions</option>
          {permissions.filter(p => p !== 'all').map((p) => (
            <option key={p} value={p}>{p.charAt(0).toUpperCase() + p.slice(1)}</option>
          ))}
        </select>

        <select
          value={filterDeterministic}
          onChange={(e) => setFilterDeterministic(e.target.value as any)}
          className="px-2 py-1.5 text-sm border border-input bg-background rounded"
        >
          <option value="all">All</option>
          <option value="true">Deterministic</option>
          <option value="false">Non-deterministic</option>
        </select>
      </div>

      {/* Tool List */}
      <div className="flex-1 overflow-y-auto p-2 space-y-2">
        {filteredTools.map((tool) => (
          <ToolCard
            key={tool.name}
            tool={tool}
            isSelected={selectedTool?.name === tool.name}
            onSelect={() => setSelectedTool(selectedTool?.name === tool.name ? null : tool)}
          />
        ))}

        {filteredTools.length === 0 && (
          <div className="flex items-center justify-center h-32 text-muted-foreground">
            No tools match current filters
          </div>
        )}
      </div>

      {/* Tool Detail Panel */}
      {selectedTool && (
        <div className="border-t border-border bg-card p-4">
          <div className="flex items-start justify-between gap-4">
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-2">
                <h3 className="font-semibold text-lg">{selectedTool.name}</h3>
                <span className={clsx(
                  'px-2 py-0.5 text-xs rounded',
                  selectedTool.permission === 'compute' && 'bg-green-500/10 text-green-500',
                  selectedTool.permission === 'browser' && 'bg-blue-500/10 text-blue-500',
                  selectedTool.permission === 'network' && 'bg-yellow-500/10 text-yellow-500',
                  selectedTool.permission === 'files' && 'bg-purple-500/10 text-purple-500',
                  selectedTool.permission === 'desktop' && 'bg-orange-500/10 text-orange-500',
                )}>
                  {selectedTool.permission}
                </span>
                {selectedTool.requires_approval && (
                  <span className="px-2 py-0.5 text-xs rounded bg-yellow-500/10 text-yellow-500">
                    Requires Approval
                  </span>
                )}
                {selectedTool.deterministic && (
                  <span className="px-2 py-0.5 text-xs rounded bg-green-500/10 text-green-500">
                    Deterministic
                  </span>
                )}
              </div>
              <p className="text-muted-foreground mb-3">{selectedTool.description}</p>

              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <span className="text-muted-foreground">Version</span>
                  <p>{selectedTool.version}</p>
                </div>
                <div>
                  <span className="text-muted-foreground">Timeout</span>
                  <p>{selectedTool.timeout_seconds}s</p>
                </div>
                <div>
                  <span className="text-muted-foreground">Max Retries</span>
                  <p>{selectedTool.max_retries}</p>
                </div>
                <div>
                  <span className="text-muted-foreground">Deterministic</span>
                  <p>{selectedTool.deterministic ? 'Yes' : 'No'}</p>
                </div>
              </div>

              {selectedTool.tags.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1">
                  {selectedTool.tags.map((tag) => (
                    <span key={tag} className="px-2 py-0.5 text-xs rounded bg-muted text-muted-foreground">
                      {tag}
                    </span>
                  ))}
                </div>
              )}
            </div>

            <div className="w-80 border-l border-border pl-4">
              <h4 className="font-medium mb-2">Input Schema</h4>
              <pre className="text-xs bg-muted p-2 rounded overflow-auto max-h-40">
                {JSON.stringify(selectedTool.input_schema, null, 2)}
              </pre>

              <h4 className="font-medium mt-3 mb-2">Output Schema</h4>
              <pre className="text-xs bg-muted p-2 rounded overflow-auto max-h-40">
                {JSON.stringify(selectedTool.output_schema, null, 2)}
              </pre>

              {selectedTool.examples.length > 0 && (
                <div className="mt-3">
                  <h4 className="font-medium mb-2">Examples</h4>
                  <div className="space-y-2">
                    {selectedTool.examples.map((ex, i) => (
                      <div key={i} className="text-xs bg-muted p-2 rounded">
                        <p className="font-mono text-green-500">Input:</p>
                        <pre className="text-xs mt-1">{JSON.stringify(ex.input || ex, null, 2)}</pre>
                        {ex.output && (
                          <>
                            <p className="font-mono text-blue-500 mt-2">Output:</p>
                            <pre className="text-xs mt-1">{JSON.stringify(ex.output, null, 2)}</pre>
                          </>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function ToolCard({ tool, isSelected, onSelect }: { tool: ToolManifest; isSelected: boolean; onSelect: () => void }) {
  return (
    <button
      onClick={onSelect}
      className={clsx(
        'w-full p-3 rounded-lg border transition-all text-left',
        'hover:border-primary/50 hover:bg-accent/30',
        isSelected && 'border-primary bg-primary/5',
        'group'
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <h4 className="font-medium text-foreground">{tool.name}</h4>
            <span className={clsx(
              'px-1.5 py-0.5 text-xs rounded',
              tool.permission === 'compute' && 'bg-green-500/10 text-green-500',
              tool.permission === 'browser' && 'bg-blue-500/10 text-blue-500',
              tool.permission === 'network' && 'bg-yellow-500/10 text-yellow-500',
              tool.permission === 'files' && 'bg-purple-500/10 text-purple-500',
              tool.permission === 'desktop' && 'bg-orange-500/10 text-orange-500',
            )}>
              {tool.permission}
            </span>
            {tool.requires_approval && (
              <span className="px-1.5 py-0.5 text-xs rounded bg-yellow-500/10 text-yellow-500">
                Approval
              </span>
            )}
            {tool.deterministic && (
              <span className="px-1.5 py-0.5 text-xs rounded bg-green-500/10 text-green-500">
                ✓ Deterministic
              </span>
            )}
          </div>
          <p className="text-sm text-muted-foreground line-clamp-2">{tool.description}</p>

          <div className="mt-2 flex flex-wrap gap-1">
            {tool.tags.slice(0, 4).map((tag) => (
              <span key={tag} className="px-1.5 py-0.5 text-xs rounded bg-muted/50 text-muted-foreground">
                {tag}
              </span>
            ))}
            {tool.tags.length > 4 && (
              <span className="px-1.5 py-0.5 text-xs rounded bg-muted/50 text-muted-foreground">
                +{tool.tags.length - 4}
              </span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-1 text-muted-foreground text-xs">
          <span>v{tool.version}</span>
          <span>•</span>
          <span>{tool.timeout_seconds}s</span>
          <span>•</span>
          <span>{tool.max_retries} retries</span>
        </div>
      </div>

      <div className={clsx('mt-3 pt-3 border-t border-border opacity-0 group-hover:opacity-100 transition-opacity')}>
        <div className="text-xs text-muted-foreground font-mono mb-2">Example:</div>
        <pre className="text-xs bg-muted p-2 rounded overflow-auto max-h-24">
          {JSON.stringify(tool.examples[0] || { input: 'N/A' }, null, 2)}
        </pre>
      </div>
    </button>
  )}