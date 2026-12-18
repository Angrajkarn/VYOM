'use client'

import { Save, Download, Upload, Undo2, Redo2, Play, RotateCw, Settings, X, ChevronDown } from 'lucide-react'
import { clsx } from 'clsx'

interface WorkflowToolbarProps {
  workflowName: string
  setWorkflowName: (name: string) => void
  onRun: () => void
  isRunning: boolean
  onExport: () => void
  onImport: (file: File) => void
  onUndo: () => void
  onRedo: () => void
  canUndo: boolean
  canRedo: boolean
}

export function WorkflowToolbar({
  workflowName,
  setWorkflowName,
  onRun,
  isRunning,
  onExport,
  onImport,
  onUndo,
  onRedo,
  canUndo,
  canRedo,
}: WorkflowToolbarProps) {
  const [importFile, setImportFile] = useState<File | null>(null)

  const handleImport = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files?.[0]) {
      onImport(e.target.files[0])
      e.target.value = ''
    }
  }

  return (
    <div className="flex items-center justify-between px-4 py-3 border-b border-border bg-card">
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-2">
          <button
            onClick={onUndo}
            disabled={!canUndo}
            className={clsx(
              'p-2 rounded-lg hover:bg-accent transition-colors disabled:opacity-50 disabled:cursor-not-allowed'
            )}
            title="Undo (Ctrl+Z)"
          >
            <Undo2 className="w-4 h-4" />
          </button>
          <button
            onClick={onRedo}
            disabled={!canRedo}
            className={clsx(
              'p-2 rounded-lg hover:bg-accent transition-colors disabled:opacity-50 disabled:cursor-not-allowed'
            )}
            title="Redo (Ctrl+Y)"
          >
            <Redo2 className="w-4 h-4" />
          </button>
        </div>

        <div className="w-px h-6 bg-border mx-2" />

        <div className="flex items-center gap-2">
          <input
            type="text"
            value={workflowName}
            onChange={(e) => setWorkflowName(e.target.value)}
            className="px-3 py-1.5 text-sm border border-input bg-background rounded-lg w-48 focus:outline-none focus:ring-2 focus:ring-ring"
            placeholder="Workflow name"
          />
        </div>
      </div>

      <div className="flex items-center gap-2">
        <div className="flex items-center gap-2">
          <label className="hidden sm:block cursor-pointer">
            <input
              type="file"
              ref={(el) => { if (el) el.style.display = 'none' }}
              accept=".json"
              onChange={(e) => e.target.files?.[0] && onImport(e.target.files[0])}
              id="import-file"
            />
            <button
              onClick={() => document.getElementById('import-file')?.click()}
              className={clsx('px-3 py-1.5 rounded-lg border border-input bg-background hover:bg-accent transition-colors text-sm')}
            >
              <Upload className="w-4 h-4 mr-1" />
              Import
            </button>
          </label>

          <button
            onClick={() => {
              const input = document.createElement('input')
              input.type = 'file'
              input.accept = '.json'
              input.onchange = (e) => e.target.files?.[0] && onImport(e.target.files[0])
              input.click()
            }}
            className={clsx('px-3 py-1.5 rounded-lg border border-input bg-background hover:bg-accent transition-colors text-sm hidden sm:block')}
          >
            <Download className="w-4 h-4 mr-1" />
            Export
          </button>

          <button
            onClick={onExport}
            className={clsx('px-3 py-1.5 rounded-lg border border-input bg-background hover:bg-accent transition-colors text-sm')}
          >
            <Download className="w-4 h-4 mr-1" />
            Export
          </button>
        </div>

        <div className="w-px h-6 bg-border mx-2" />

        <button
          onClick={onRun}
          disabled={isRunning}
          className={clsx(
            'flex items-center gap-2 px-4 py-2 rounded-lg font-medium transition-colors',
            isRunning
              ? 'bg-muted text-muted-foreground cursor-not-allowed'
              : 'bg-primary text-primary-foreground hover:bg-primary/90'
          )}
        >
          {isRunning ? (
            <>
              <svg className="w-4 h-4 animate-spin" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
              </svg>
              Running...
            </>
          ) : (
            <>
              <Play className="w-4 h-4" />
              Run Workflow
            </>
          )}
        </button>
      </div>
    </div>
  )
}