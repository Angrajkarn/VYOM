'use client'

import { useState, useEffect } from 'react'
import { Brain, X, ChevronDown, ChevronUp, Settings, Zap, Sparkles, Menu, X as XIcon } from 'lucide-react'
import { clsx } from 'clsx'

interface VYOMToggleProps {
  isEnabled?: boolean
  onToggle?: (enabled: boolean) => void
}

export function VYOMToggle({ isEnabled = true, onToggle }: VYOMToggleProps) {
  const [isExpanded, setIsExpanded] = useState(false)
  const [isMinimized, setIsMinimized] = useState(false)
  const [position, setPosition] = useState({ x: 20, y: 20 })
  const [isDragging, setIsDragging] = useState(false)
  const dragOffset = { x: 0, y: 0 }

  // Persist position in localStorage
  useEffect(() => {
    const saved = localStorage.getItem('vyom-toggle-position')
    if (saved) {
      try {
        setPosition(JSON.parse(saved))
      } catch {}
  }, [])

  useEffect(() => {
    localStorage.setItem('vyom-toggle-position', JSON.stringify(position))
  }, [position])

  const handleMouseDown = (e: React.MouseEvent) => {
    if (isMinimized) return
    setIsDragging(true)
    dragOffset.x = e.clientX - position.x
    dragOffset.y = e.clientY - position.y
    e.preventDefault()
  }

  useEffect(() => {
    if (isDragging) {
      const handleMove = (e: MouseEvent) => {
        const x = Math.max(0, Math.min(window.innerWidth - 56, e.clientX - dragOffset.x))
        const y = Math.max(0, Math.min(window.innerHeight - 56, e.clientY - dragOffset.y))
        setPosition({ x, y })
      }
      const handleUp = () => setIsDragging(false)
      window.addEventListener('mousemove', handleMove)
      window.addEventListener('mouseup', handleUp)
      return () => {
        window.removeEventListener('mousemove', handleMove)
        window.removeEventListener('mouseup', handleUp)
      }
    }, [isDragging])

  const toggleExpand = () => setIsExpanded(!isExpanded)
  const toggleMinimize = () => setIsMinimized(!isMinimized)
  const handleToggle = () => onToggle?.(!isEnabled)

  if (isMinimized) {
    return (
      <button
        onClick={toggleMinimize}
        className="fixed bottom-4 right-4 z-50 p-3 rounded-full bg-primary text-primary-foreground shadow-lg shadow-primary/25 hover:scale-105 transition-transform duration-200"
        aria-label="Expand VYOM"
        title="Expand VYOM"
      >
        <Sparkles className="w-5 h-5 text-primary-foreground animate-pulse" />
      </div>
    )
  }

  return (
    <div
      className={clsx(
        'fixed z-[100] transition-all duration-300',
        'bg-card border border-border shadow-xl shadow-primary/10',
        'rounded-xl overflow-hidden',
        isExpanded ? 'w-72' : 'w-12',
        'animate-in fade-in zoom-in-95 duration-200'
      )}
      style={{
        left: position.x,
        top: position.y,
        cursor: isDragging ? 'grabbing' : 'grab',
      }}
      onMouseDown={handleMouseDown}
    >
      {/* Header */}
      <div className={clsx(
        'flex items-center justify-between p-3 pr-8',
        'bg-primary/5 border-b border-border',
        'cursor-move select-none'
      )}
        onMouseDown={handleMouseDown}
      >
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-purple-600 to-purple-400 flex items-center justify-center">
              <Brain className="w-4 h-4 text-white" />
            </div>
            <span className="font-semibold text-sm text-foreground">VYOM</span>
            {isEnabled && <span className="px-1.5 py-0.5 text-xs rounded-full bg-green-500/20 text-green-500">LIVE</span>}
          </div>
          <div className="flex items-center gap-1">
            <button
              onClick={toggleExpand}
              className={clsx(
                'p-1.5 rounded transition-colors',
                isExpanded ? 'bg-primary/10 text-primary' : 'hover:bg-muted'
              )}
              aria-label="Expand/Collapse"
              title="Expand/Collapse"
            >
              {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>
            <button
              onClick={toggleMinimize}
              className="p-1.5 rounded hover:bg-muted transition-colors"
              aria-label="Minimize"
              title="Minimize to floating button"
            >
              <XIcon className="w-4 h-4" />
            </button>
          </div>
        </div>

      {/* Expanded Content */}
      {isExpanded && (
        <div className="p-3 space-y-3 animate-in fade-in slide-in-from-top-2 duration-200">
          {/* Status */}
          <div className="flex items-center gap-2 p-2 bg-muted/50 rounded-lg">
            <Zap className="w-4 h-4 text-primary" />
            <div className="flex-1">
              <p className="text-xs font-medium text-foreground">VYOM Active</p>
              <p className="text-xs text-muted-foreground">Autonomous agent ready</p>
            </div>
            <label className="relative inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                defaultChecked={true}
                className="sr-only peer"
                onChange={(e) => onToggle?.(e.target.checked)}
              />
              <span className="relative w-10 h-5 bg-muted peer-focus:ring-2 peer-focus:ring-primary peer-focus:ring-offset-2 rounded-full peer peer-checked:after:translate-x-full rtl:peer-checked:after:-translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:start-[2px] after:bg-white after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-primary peer-checked:after:border-primary"></span>
            </div>
          </div>

          {/* Quick Actions */}
          <div className="space-y-2">
            <button className={clsx(
              'w-full flex items-center gap-2 px-3 py-2 text-sm rounded-lg transition-colors',
              'hover:bg-primary/10 text-primary border border-primary/20'
            )}>
              <Sparkles className="w-4 h-4" />
              <span>New Task</span>
            </button>
            <button className={clsx(
              'w-full flex items-center gap-2 px-3 py-2 text-sm rounded-lg transition-colors',
              'hover:bg-accent text-foreground border border-border'
            )}>
              <Zap className="w-4 h-4" />
              <span>Run Workflow</span>
            </button>
            <button className={clsx(
              'w-full flex items-center gap-2 px-3 py-2 text-sm rounded-lg transition-colors',
              'hover:bg-accent text-foreground border border-border'
            )}>
              <Settings className="w-4 h-4" />
              <span>Settings</span>
            </button>
          </div>

          {/* Status */}
          <div className="pt-2 border-t border-border">
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
                <span>Ready</span>
              </span>
              <span className="flex-1 text-center">v0.1.0</span>
              <span className="flex items-center gap-1">
                <Brain className="w-3 h-3" />
                <span>AI Ready</span>
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Subtle glow effect when expanded */}
      {isExpanded && (
        <div className="absolute inset-0 bg-gradient-to-r from-purple-500/10 to-purple-600/10 rounded-xl blur-2xl opacity-50 pointer-events-none" />
      )}
    </div>
  )
}