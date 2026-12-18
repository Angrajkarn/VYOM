'use client'

import { useState } from 'react'
import { Save, RotateCw, Download, Upload, Trash2, Settings, X, ChevronDown } from 'lucide-react'
import { clsx } from 'clsx'

interface WorkflowSettingsProps {
  isOpen: boolean
  onClose: () => void
  workflowName: string
  setWorkflowName: (name: string) => void
  onExport: () => void
  onImport: (file: File) => void
  onDuplicate: () => void
  onDelete: () => void
}

export function WorkflowSettings({
  isOpen,
  onClose,
  workflowName,
  setWorkflowName,
  onExport,
  onImport,
  onDuplicate,
  onDelete,
}: WorkflowSettingsProps) {
  const [activeTab, setActiveTab] = useState('general')
  const [importFile, setImportFile] = useState<File | null>(null)

  if (!isOpen) return null

  const handleImport = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files?.[0]) {
      onImport(e.target.files[0])
      e.target.value = ''
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="fixed inset-0 bg-black/50" onClick={onClose} />
      <div className="relative bg-card rounded-lg shadow-xl w-full max-w-2xl mx-4 max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-border">
          <h2 className="text-lg font-semibold">Workflow Settings</h2>
          <button onClick={onClose} className="p-2 rounded-lg hover:bg-accent transition-colors">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-border">
          {['general', 'triggers', 'variables', 'advanced'].map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={clsx(
                'px-4 py-2 text-sm font-medium border-b-2 transition-colors',
                activeTab === tab
                  ? 'border-primary text-primary'
                  : 'border-transparent text-muted-foreground hover:text-foreground'
              )}
            >
              {tab.charAt(0).toUpperCase() + tab.slice(1)}
            </button>
          ))}
        </div>

        {/* Tab Content */}
        <div className="flex-1 overflow-y-auto p-4 space-y-6">
          {activeTab === 'general' && (
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-1">Workflow Name</label>
                <input
                  type="text"
                  value={workflowName}
                  onChange={(e) => setWorkflowName(e.target.value)}
                  className="w-full px-3 py-2 border border-input bg-background rounded-lg focus:outline-none focus:ring-2 focus:ring-ring"
                />
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">Description</label>
                <textarea
                  rows={3}
                  className="w-full px-3 py-2 border border-input bg-background rounded-lg focus:outline-none focus:ring-2 focus:ring-ring"
                  placeholder="Optional description..."
                />
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">Tags</label>
                <input
                  type="text"
                  className="w-full px-3 py-2 border border-input bg-background rounded-lg focus:outline-none focus:ring-2 focus:ring-ring"
                  placeholder="tag1, tag2, tag3"
                />
              </div>

              <div className="flex items-center gap-4 p-3 bg-muted/50 rounded-lg">
                <label className="flex items-center gap-2 text-sm">
                  <input type="checkbox" className="rounded border-input" />
                  <span>Auto-run on trigger</span>
                </label>
                <label className="flex items-center gap-2 text-sm">
                  <input type="checkbox" className="rounded border-input" />
                  <span>Enable parallel execution</span>
                </label>
              </div>
            </div>
          )}

          {activeTab === 'triggers' && (
            <div className="space-y-4">
              <h4 className="font-medium">Workflow Triggers</h4>
              <div className="space-y-3">
                {[
                  { id: 'manual', label: 'Manual', desc: 'Run manually from UI or API' },
                  { id: 'schedule', label: 'Schedule', desc: 'Run on a cron schedule' },
                  { id: 'webhook', label: 'Webhook', desc: 'Trigger via HTTP webhook' },
                  { id: 'event', label: 'Event', desc: 'Trigger on system events' },
                ].map((trigger) => (
                  <div key={trigger.id} className="p-3 border border-border rounded-lg">
                    <div className="flex items-center justify-between">
                      <div>
                        <span className="font-medium">{trigger.label}</span>
                        <p className="text-sm text-muted-foreground">{trigger.desc}</p>
                      </div>
                      <label className="relative inline-flex items-center cursor-pointer">
                        <input type="checkbox" className="sr-only peer" defaultChecked />
                        <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-primary/30 rounded-full peer peer-checked:after:translate-x-full rtl:peer-checked:after:-translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:start-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-primary"></div>
                      </label>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === 'variables' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h4 className="font-medium">Workflow Variables</h4>
                <button className="px-3 py-1.5 text-sm bg-primary text-primary-foreground rounded hover:bg-primary/90">
                  + Add Variable
                </button>
              </h4>
              <div className="space-y-2">
                {[
                  { name: 'COMPANY_LIST', value: '["OpenAI", "Anthropic", "Google"]', scope: 'global', type: 'array' },
                  { name: 'MAX_RESULTS', value: '50', scope: 'workflow', type: 'number' },
                  { name: 'OUTPUT_PATH', value: '/workspace/reports', scope: 'local', type: 'string' },
                ].map((v) => (
                  <div key={v.name} className="flex items-center gap-3 p-2 bg-muted/50 rounded">
                    <span className="font-mono text-sm font-medium">{v.name}</span>
                    <span className="px-2 py-0.5 text-xs rounded bg-muted text-muted-foreground">{v.type}</span>
                    <span className="px-1.5 py-0.5 text-xs rounded bg-muted/50 text-muted-foreground">{v.scope}</span>
                    <span className="text-xs text-muted-foreground truncate max-w-[200px]">{v.value}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === 'advanced' && (
            <div className="space-y-4">
              <div>
                <h4 className="font-medium mb-2">Execution Settings</h4>
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <span className="font-medium">Max Concurrent Steps</span>
                      <p className="text-sm text-muted-foreground">Maximum steps to run in parallel</p>
                    </div>
                    <input type="number" value={4} min={1} max={20} className="w-20 px-2 py-1 border border-input bg-background rounded" />
                  </div>
                  <div className="flex items-center justify-between">
                    <div>
                      <span className="font-medium">Default Timeout</span>
                      <p className="text-sm text-muted-foreground">Seconds before step times out</p>
                    </div>
                    <input type="number" value={300} min={30} max={3600} className="w-20 px-2 py-1 border border-input bg-background rounded" />
                  </div>
                  <div className="flex items-center justify-between">
                    <div>
                      <span className="font-medium">Max Retries</span>
                      <p className="text-sm text-muted-foreground">Retry failed steps</p>
                    </div>
                    <input type="number" value={2} min={0} max={10} className="w-20 px-2 py-1 border border-input bg-background rounded" />
                  </div>
                </div>
              </div>

              <div className="border-t border-border pt-4">
                <h4 className="font-medium mb-2">Danger Zone</h4>
                <div className="space-y-2">
                  <button onClick={onDuplicate} className="w-full px-3 py-2 border border-input bg-background rounded hover:bg-accent transition-colors">
                    Duplicate Workflow
                  </button>
                  <button onClick={onDelete} className="w-full px-3 py-2 border border-red-500 bg-background text-red-500 rounded hover:bg-red-500/10 transition-colors">
                    <Trash2 className="w-4 h-4 mr-2" />
                    Delete Workflow
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Action Buttons */}
          <div className="flex items-center justify-end gap-2 pt-4 border-t border-border">
            <button onClick={onClose} className="px-4 py-2 border border-input bg-background rounded hover:bg-accent transition-colors">
              Cancel
            </button>
            <button onClick={onExport} className="px-4 py-2 border border-input bg-background rounded hover:bg-accent transition-colors">
              <Download className="w-4 h-4 mr-1" />
              Export
            </button>
            <button className="px-4 py-2 bg-primary text-primary-foreground rounded hover:bg-primary/90 transition-colors">
              Save Changes
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}