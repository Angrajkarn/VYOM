'use client'

import { useState, useMemo } from 'react'
import { FolderOpen, FileText, ChevronRight, ChevronDown, Search, Upload, Download, MoreVertical } from 'lucide-react'
import { clsx } from 'clsx'

interface FileNode {
  id: string
  name: string
  type: 'file' | 'folder'
  path: string
  size?: number
  children?: FileNode[]
  modified?: string
}

const mockFiles: FileNode[] = [
  {
    id: '1',
    name: 'workspace',
    type: 'folder',
    path: '/workspace',
    children: [
      {
        id: '2',
        name: 'data',
        type: 'folder',
        path: '/workspace/data',
        children: [
          { id: '3', name: 'input.csv', type: 'file', path: '/workspace/data/input.csv', size: 1024 },
          { id: '4', name: 'output.json', type: 'file', path: '/workspace/data/output.json', size: 2048 },
        ],
      },
      {
        id: '5',
        name: 'scripts',
        type: 'folder',
        path: '/workspace/scripts',
        children: [
          { id: '6', name: 'process.py', type: 'file', path: '/workspace/scripts/process.py', size: 512 },
          { id: '7', name: 'analyze.js', type: 'file', path: '/workspace/scripts/analyze.js', size: 768 },
        ],
      },
      { id: '8', name: 'README.md', type: 'file', path: '/workspace/README.md', size: 256 },
      { id: '9', name: 'config.yaml', type: 'file', path: '/workspace/config.yaml', size: 128 },
    ],
  },
  {
    id: '10',
    name: 'downloads',
    type: 'folder',
    path: '/downloads',
    children: [
      { id: '11', name: 'report.pdf', type: 'file', path: '/downloads/report.pdf', size: 51200 },
    ],
  },
]

function FileTree({ nodes, searchQuery, onSelect, selectedPath, expandedFolders, onToggleFolder }: {
  nodes: FileNode[]
  searchQuery: string
  onSelect: (node: FileNode) => void
  selectedPath: string
  expandedFolders: Set<string>
  onToggleFolder: (path: string) => void
}) {
  const filteredNodes = useMemo(() => {
    if (!searchQuery) return nodes

    const filterNode = (node: FileNode): FileNode | null => {
      const matches = node.name.toLowerCase().includes(searchQuery.toLowerCase())
      if (node.type === 'file') {
        return matches ? node : null
      }
      const filteredChildren = node.children?.map(filterNode).filter(Boolean) as FileNode[] | undefined
      if (matches || (filteredChildren && filteredChildren.length > 0)) {
        return { ...node, children: filteredChildren }
      }
      return null
    }

    return nodes.map(filterNode).filter(Boolean) as FileNode[]
  }, [nodes, searchQuery])

  const renderNode = (node: FileNode, depth = 0) => {
    const isExpanded = expandedFolders.has(node.path)
    const isSelected = selectedPath === node.path
    const hasChildren = node.children && node.children.length > 0

    if (node.type === 'file') {
      return (
        <div
          key={node.id}
          className={clsx(
            'flex items-center gap-2 px-2 py-1.5 rounded text-sm transition-colors',
            'hover:bg-accent cursor-pointer',
            isSelected && 'bg-primary/10 text-primary'
          )}
          onClick={() => onSelect(node)}
          style={{ paddingLeft: `${16 + depth * 16}px` }}
        >
          <FileText className={clsx('w-4 h-4', isSelected ? 'text-primary' : 'text-muted-foreground')} />
          <span className="truncate flex-1">{node.name}</span>
          {node.size && (
            <span className="text-xs text-muted-foreground">
              {(node.size / 1024).toFixed(1)} KB
            </span>
          )}
        </div>
      )
    }

    return (
      <div key={node.id}>
        <div
          className={clsx(
            'flex items-center gap-2 px-2 py-1.5 rounded text-sm transition-colors',
            'hover:bg-accent cursor-pointer',
            isSelected && 'bg-primary/10 text-primary'
          )}
          onClick={() => onToggleFolder(node.path)}
          style={{ paddingLeft: `${16 + depth * 16}px` }}
        >
          {isExpanded ? (
            <ChevronDown className={clsx('w-4 h-4', isSelected ? 'text-primary' : 'text-muted-foreground')} />
          ) : (
            <ChevronRight className={clsx('w-4 h-4', isSelected ? 'text-primary' : 'text-muted-foreground')} />
          )}
          <FolderOpen className={clsx('w-4 h-4', isSelected ? 'text-primary' : 'text-muted-foreground')} />
          <span className="truncate flex-1 font-medium">{node.name}</span>
        </div>
        {isExpanded && (
          <div>
            {node.children?.map((child) => renderNode(child, depth + 1))}
          </div>
        )}
      </div>
    )
  }

  return <>{filteredNodes.map((node) => renderNode(node))}</>
}

export function FileExplorer() {
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedPath, setSelectedPath] = useState<string>('')
  const [expandedFolders, setExpandedFolders] = useState<Set<string>>(new Set(['/workspace', '/workspace/data', '/workspace/scripts']))

  const handleSelect = (node: FileNode) => {
    setSelectedPath(node.path)
  }

  const handleToggleFolder = (path: string) => {
    setExpandedFolders((prev) => {
      const next = new Set(prev)
      if (next.has(path)) next.delete(path)
      else next.add(path)
      return next
    })
  }

  return (
    <div className="flex flex-col h-full bg-background">
      {/* Toolbar */}
      <div className="flex items-center gap-2 p-2 border-b border-border bg-card">
        <Search className="w-4 h-4 text-muted-foreground" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="Search files..."
          className={clsx(
            'flex-1 px-3 py-1.5 rounded-lg border border-input bg-background',
            'focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent',
            'text-sm'
          )}
        />
        <button className="p-2 rounded-lg hover:bg-accent transition-colors" title="New file">
          <Upload className="w-4 h-4" />
        </button>
        <button className="p-2 rounded-lg hover:bg-accent transition-colors" title="New folder">
          <FolderOpen className="w-4 h-4" />
        </button>
        <button className="p-2 rounded-lg hover:bg-accent transition-colors" title="Download">
          <Download className="w-4 h-4" />
        </button>
      </div>

      {/* File Tree */}
      <div className="flex-1 overflow-y-auto p-2">
        <FileTree
          nodes={mockFiles}
          searchQuery={searchQuery}
          onSelect={handleSelect}
          selectedPath={selectedPath}
          expandedFolders={expandedFolders}
          onToggleFolder={handleToggleFolder}
        />
      </div>
    </div>
  )
}