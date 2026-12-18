'use client'

import { useState, useRef } from 'react'
import { Send, RotateCw, Settings, X, ChevronDown, ChevronUp } from 'lucide-react'
import { clsx } from 'clsx'
import { useTaskStore } from '@/stores/useTaskStore'
import type { ExecutionMode } from '@/types'

const MODES: { value: ExecutionMode; label: string; description: string }[] = [
  { value: 'ultra_fast', label: 'Ultra Fast', description: 'Deterministic only, no LLM' },
  { value: 'balanced', label: 'Balanced', description: 'Default: deterministic + LLM for planning' },
  { value: 'deep_reasoning', label: 'Deep Reasoning', description: 'Extended reasoning, more LLM calls' },
  { value: 'research', label: 'Research', description: 'Multi-source research, citations' },
  { value: 'computer_use', label: 'Computer Use', description: 'Desktop/browser automation' },
  { value: 'fully_local', label: 'Fully Local', description: 'Only local models' },
  { value: 'cost_optimized', label: 'Cost Optimized', description: 'Minimize API costs' },
]

export function TaskComposer({ onPlanCreated }: { onPlanCreated: () => void }) {
  const [goal, setGoal] = useState('')
  const [source, setSource] = useState('')
  const [mode, setMode] = useState<ExecutionMode>('balanced')
  const [priority, setPriority] = useState(0)
  const [runs, setRuns] = useState(1)
  const [interval, setInterval] = useState(60)
  const [retention, setRetention] = useState(0)
  const [showOptions, setShowOptions] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const sourceRef = useRef<HTMLTextAreaElement>(null)

  const { setCurrentPlan } = useTaskStore()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!goal.trim()) return

    setIsSubmitting(true)
    try {
      // Call API to create plan
      const response = await fetch('/api/plan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          goal,
          source,
          mode,
          priority,
          runs,
          interval,
          retention,
        }),
      })

      if (!response.ok) throw new Error('Failed to create plan')

      const plan = await response.json()
      setCurrentPlan(plan)
      onPlanCreated()
    } catch (error) {
      console.error('Failed to create plan:', error)
      alert('Failed to create plan. Please try again.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="flex flex-col h-full p-6 overflow-y-auto">
      <div className="max-w-3xl mx-auto w-full space-y-6">
        {/* Header */}
        <div className="text-center space-y-2">
          <h1 className="text-3xl font-bold text-foreground">What should we run?</h1>
          <p className="text-muted-foreground">
            Describe your objective in natural language, or paste data to process
          </p>
        </div>

        {/* Composer Form */}
        <form onSubmit={handleSubmit} className="space-y-6">
          {/* Objective */}
          <div className="space-y-2">
            <label htmlFor="goal" className="block text-sm font-medium text-foreground">
              Objective
            </label>
            <input
              id="goal"
              type="text"
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
              placeholder="Deduplicate then sort and count"
              className={clsx(
                'w-full px-4 py-3 rounded-lg border border-input bg-background',
                'focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent',
                'text-lg'
              )}
              maxLength={500}
              required
              autoFocus
            />
            <p className="text-xs text-muted-foreground">
              Separate stages with "then" or "→" for sequential execution
            </p>
          </div>

          {/* Source Text */}
          <div className="space-y-2">
            <label htmlFor="source" className="block text-sm font-medium text-foreground">
              Source text (optional)
            </label>
            <textarea
              id="source"
              ref={sourceRef}
              value={source}
              onChange={(e) => setSource(e.target.value)}
              placeholder="Paste notes, a list, Markdown or HTML here…"
              className={clsx(
                'w-full px-4 py-3 rounded-lg border border-input bg-background',
                'focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent',
                'font-mono text-sm resize-y min-h-[120px]'
              )}
              maxLength={100000}
            />
          </div>

          {/* Execution Settings */}
          <details className={clsx('group', showOptions && 'open')}>
            <summary className={clsx(
              'flex items-center gap-2 cursor-pointer text-sm font-medium text-foreground',
              'hover:text-primary transition-colors'
            )}>
              <Settings className="w-4 h-4" />
              Execution settings
              <ChevronDown className={clsx('w-4 h-4 text-muted-foreground transition-transform', showOptions && 'rotate-180')} />
            </summary>

            <div className="mt-4 space-y-4 p-4 rounded-lg border border-border bg-muted/50">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Planning Mode */}
                <div className="space-y-2">
                  <label className="block text-sm font-medium text-foreground">Planning mode</label>
                  <select
                    value={mode}
                    onChange={(e) => setMode(e.target.value as ExecutionMode)}
                    className={clsx(
                      'w-full px-3 py-2 rounded-lg border border-input bg-background',
                      'focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent'
                    )}
                  >
                    {MODES.map((m) => (
                      <option key={m.value} value={m.value}>
                        {m.label} — {m.description}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Priority */}
                <div className="space-y-2">
                  <label className="block text-sm font-medium text-foreground">Priority</label>
                  <select
                    value={priority}
                    onChange={(e) => setPriority(Number(e.target.value))}
                    className={clsx(
                      'w-full px-3 py-2 rounded-lg border border-input bg-background',
                      'focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent'
                    )}
                  >
                    <option value={5}>High</option>
                    <option value={0}>Normal</option>
                    <option value={-5}>Low</option>
                  </select>
                </div>

                {/* Total Runs */}
                <div className="space-y-2">
                  <label className="block text-sm font-medium text-foreground">Total runs</label>
                  <input
                    type="number"
                    value={runs}
                    onChange={(e) => setRuns(Math.max(1, Math.min(100, Number(e.target.value))))}
                    min={1}
                    max={100}
                    className={clsx(
                      'w-full px-3 py-2 rounded-lg border border-input bg-background',
                      'focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent'
                    )}
                  />
                </div>

                {/* Minutes between runs */}
                <div className="space-y-2">
                  <label className="block text-sm font-medium text-foreground">Minutes between runs</label>
                  <input
                    type="number"
                    value={interval}
                    onChange={(e) => setInterval(Math.max(1, Math.min(43200, Number(e.target.value))))}
                    min={1}
                    max={43200}
                    className={clsx(
                      'w-full px-3 py-2 rounded-lg border border-input bg-background',
                      'focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent'
                    )}
                  />
                </div>

                {/* Retention */}
                <div className="space-y-2">
                  <label className="block text-sm font-medium text-foreground">Delete finished task after</label>
                  <select
                    value={retention}
                    onChange={(e) => setRetention(Number(e.target.value))}
                    className={clsx(
                      'w-full px-3 py-2 rounded-lg border border-input bg-background',
                      'focus:outline-none focus:ring-2 focus:ring-ring focus:border-transparent'
                    )}
                  >
                    <option value={0}>Keep until deleted</option>
                    <option value={3600}>1 hour</option>
                    <option value={86400}>1 day</option>
                    <option value={604800}>7 days</option>
                    <option value={2592000}>30 days</option>
                  </select>
                </div>
              </div>
            </div>
          </details>

          {/* Action Buttons */}
          <div className="flex gap-3 pt-4">
            <button
              type="button"
              className="flex-1 px-4 py-3 rounded-lg border border-input bg-background text-foreground hover:bg-accent transition-colors"
            >
              <RotateCw className="w-4 h-4 mr-2 inline" />
              Plan
            </button>
            <button
              type="submit"
              disabled={isSubmitting || !goal.trim()}
              className={clsx(
                'flex-1 px-4 py-3 rounded-lg text-white font-medium transition-colors',
                'disabled:opacity-50 disabled:cursor-not-allowed',
                isSubmitting ? 'bg-muted' : 'bg-primary hover:bg-primary/90'
              )}
            >
              {isSubmitting ? 'Creating plan...' : 'Run task'}
              <Send className="w-4 h-4 ml-2 inline" />
            </button>
          </div>
        </form>

        {/* Examples */}
        <div className="border-t border-border pt-6">
          <h3 className="text-sm font-medium text-foreground mb-3">Example objectives</h3>
          <div className="flex flex-wrap gap-2">
            {[
              'Deduplicate then sort and count',
              'Extract links then research',
              'Snapshot then OCR',
              'Count keywords then sort',
              'Research then export CSV',
            ].map((ex) => (
              <button
                key={ex}
                type="button"
                onClick={() => setGoal(ex)}
                className="px-3 py-1.5 text-sm rounded-lg border border-border bg-background hover:bg-accent hover:border-primary transition-colors"
              >
                {ex}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}