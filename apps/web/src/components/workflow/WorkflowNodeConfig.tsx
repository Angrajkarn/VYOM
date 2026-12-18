'use client'

import { useState, useMemo } from 'react'
import { Trash2, Save, X, ChevronDown, Globe, Database, Lock, Zap, GitBranch, Clock, FileText, Mail, Settings } from 'lucide-react'
import { clsx } from 'clsx'

interface WorkflowNodeConfigProps {
  node: any
  nodes: any[]
  edges: any[]
  variables: Record<string, any>
  onUpdate: (data: any) => void
  onDelete: () => void
}

export function WorkflowNodeConfig({ node, nodes, edges, variables, onUpdate, onDelete }: WorkflowNodeConfigProps) {
  const [activeTab, setActiveTab] = useState('config')
  const [localData, setLocalData] = useState({ ...node.data })

  const incomingEdges = edges.filter((e: any) => e.target === node.id)
  const outgoingEdges = edges.filter((e: any) => e.source === node.id)
  const sourceNodes = incomingEdges.map((e: any) => nodes.find((n: any) => n.id === e.source)).filter(Boolean)
  const targetNodes = outgoingEdges.map((e: any) => nodes.find((n: any) => n.id === e.target)).filter(Boolean)

  const handleChange = (key: string, value: any) => {
    setLocalData(prev => ({ ...prev, [key]: value }))
  }

  const save = () => {
    onUpdate(localData)
    setActiveTab('config')
  }

  const tabs = [
    { id: 'config', label: 'Configuration', icon: Settings },
    { id: 'inputs', label: 'Inputs', icon: Database },
    { id: 'outputs', label: 'Outputs', icon: Globe },
    { id: 'connections', label: 'Connections', icon: GitBranch },
  ]

  return (
    <div className="flex flex-col h-full">
      {/* Tabs */}
      <div className="flex border-b border-border mb-4">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={clsx(
              'px-3 py-2 text-sm font-medium border-b-2 transition-colors',
              activeTab === tab.id
                ? 'border-primary text-primary'
                : 'border-transparent text-muted-foreground hover:text-foreground'
            )}
          >
            <tab.icon className="w-4 h-4 mr-1" />
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      <div className="flex-1 overflow-y-auto space-y-4">
        {activeTab === 'config' && <ConfigTab node={node} data={localData} onChange={handleChange} type={node.type} />}
        {activeTab === 'inputs' && <InputsTab node={node} data={localData} onChange={handleChange} variables={variables} />}
        {activeTab === 'outputs' && <OutputsTab node={node} data={localData} onChange={handleChange} />}
        {activeTab === 'connections' && <ConnectionsTab node={node} sourceNodes={sourceNodes} targetNodes={targetNodes} />}
      </div>

      {/* Actions */}
      <div className="flex items-center justify-between pt-4 border-t border-border">
        <div className="flex items-center gap-2">
          <button onClick={onDelete} className="px-3 py-1.5 text-sm text-red-500 hover:bg-red-500/10 rounded transition-colors">
            <Trash2 className="w-4 h-4 mr-1" />
            Delete Node
          </button>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => setActiveTab('config')} className="px-3 py-1.5 text-sm border border-input bg-background rounded hover:bg-accent transition-colors">
            Cancel
          </button>
          <button onClick={save} className="px-3 py-1.5 text-sm bg-primary text-primary-foreground rounded hover:bg-primary/90 transition-colors">
            <Save className="w-4 h-4 mr-1" />
            Save Changes
          </button>
        </div>
      </div>
    </div>
  )

  function handleChange(key: string, value: any) {
    setLocalData(prev => ({ ...prev, [key]: value }))
  }

  function ConfigTab({ node, data, onChange, type }: any) {
    const configs: Record<string, JSX.Element> = {
      trigger: <TriggerConfig data={data} onChange={onChange} />,
      tool: <ToolConfig data={data} onChange={onChange} />,
      condition: <ConditionConfig data={data} onChange={onChange} />,
      loop: <LoopConfig data={data} onChange={onChange} />,
      variable: <VariableConfig data={data} onChange={onChange} />,
      transform: <TransformConfig data={data} onChange={onChange} />,
      notification: <NotificationConfig data={data} onChange={onChange} />,
    }

    return configs[type] || <div className="text-center py-8 text-muted-foreground">No configuration for this node type</div>
  }

  function TriggerConfig({ data, onChange }: any) {
    return (
      <div className="space-y-4">
        <div>
          <label className="block text-sm font-medium mb-1">Trigger Type</label>
          <select value={data.triggerType || 'manual'} onChange={(e) => onChange('triggerType', e.target.value)} className="w-full px-3 py-2 border border-input bg-background rounded">
            <option value="manual">Manual</option>
            <option value="schedule">Schedule</option>
            <option value="webhook">Webhook</option>
            <option value="event">Event</option>
          </select>
        </div>

        {data.triggerType === 'schedule' && (
          <div className="space-y-3">
            <div>
              <label className="block text-sm font-medium mb-1">Cron Expression</label>
              <input type="text" value={data.cron || ''} onChange={(e) => onChange('cron', e.target.value)} placeholder="0 0 * * *" className="w-full px-3 py-2 border border-input bg-background rounded font-mono text-sm" />
              <p className="text-xs text-muted-foreground mt-1">Standard cron format (minute hour day month weekday)</p>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Timezone</label>
              <select value={data.timezone || 'UTC'} onChange={(e) => onChange('timezone', e.target.value)} className="w-full px-3 py-2 border border-input bg-background rounded">
                <option value="UTC">UTC</option>
                <option value="America/New_York">America/New_York</option>
                <option value="America/Los_Angeles">America/Los_Angeles</option>
                <option value="Europe/London">Europe/London</option>
                <option value="Asia/Tokyo">Asia/Tokyo</option>
              </select>
            </div>
          </div>
        )}

        {data.triggerType === 'webhook' && (
          <div className="space-y-3">
            <div>
              <label className="block text-sm font-medium mb-1">Webhook Path</label>
              <input type="text" value={data.webhookPath || ''} onChange={(e) => onChange('webhookPath', e.target.value)} placeholder="/webhook/my-trigger" className="w-full px-3 py-2 border border-input bg-background rounded" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Secret (optional)</label>
              <input type="password" value={data.webhookSecret || ''} onChange={(e) => onChange('webhookSecret', e.target.value)} placeholder="Secret for signature verification" className="w-full px-3 py-2 border border-input bg-background rounded" />
            </div>
          </div>
        )}

        {data.triggerType === 'event' && (
          <div className="space-y-3">
            <div>
              <label className="block text-sm font-medium mb-1">Event Name</label>
              <input type="text" value={data.eventName || ''} onChange={(e) => onChange('eventName', e.target.value)} placeholder="user.created" className="w-full px-3 py-2 border border-input bg-background rounded" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Event Filter (JSONPath)</label>
              <input type="text" value={data.eventFilter || ''} onChange={(e) => onChange('eventFilter', e.target.value)} placeholder="$.user.role === 'admin'" className="w-full px-3 py-2 border border-input bg-background rounded font-mono text-sm" />
            </div>
          </div>
        )}
      </div>
    )

    function ToolConfig({ data, onChange }: any) {
      return (
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Tool</label>
            <select value={data.toolName || ''} onChange={(e) => onChange('toolName', e.target.value)} className="w-full px-3 py-2 border border-input bg-background rounded">
              <option value="">Select tool...</option>
              <optgroup label="Compute">
                <option value="count">Count</option>
                <option value="deduplicate">Deduplicate</option>
                <option value="sort">Sort</option>
                <option value="keywords">Keywords</option>
                <option value="checksum">Checksum</option>
                <option value="links">Links</option>
                <option value="headings">Headings</option>
              </optgroup>
              <optgroup label="Browser">
                <option value="snapshot">Snapshot</option>
                <option value="html">HTML Extract</option>
                <option value="page">Page Fetch</option>
              </optgroup>
              <optgroup label="Network">
                <option value="research">Research</option>
                <option value="github">GitHub</option>
              </optgroup>
              <optgroup label="Files/Desktop">
                <option value="file">File Read</option>
                <option value="desktop">Desktop Preview</option>
                <option value="ocr">OCR</option>
              </optgroup>
            </select>
          </div>

          {data.toolName && (
            <div className="space-y-3">
              <h4 className="font-medium">Tool Configuration</h4>
              <pre className="bg-muted p-3 rounded text-xs overflow-auto max-h-64">{JSON.stringify(data.config || {}, null, 2)}</pre>
              <button className="text-sm text-primary hover:underline" onClick={() => alert('Open tool config editor')}>Edit Configuration</button>
            </div>
          )}
        </div>
      </div>
    )

    function ConditionConfig({ data, onChange }: any) {
      return (
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Expression</label>
            <textarea value={data.expression || ''} onChange={(e) => onChange('expression', e.target.value)} placeholder="e.g., $.value > 10 || $.status === 'active'" className="w-full px-3 py-2 border border-input bg-background rounded font-mono text-sm" rows={3} />
            <p className="text-xs text-muted-foreground mt-1">Use JSONPath syntax. Available: $.variable, $.step_id.output.field</p>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">True Branch Label</label>
              <input type="text" value={data.trueLabel || 'Yes'} onChange={(e) => onChange('trueLabel', e.target.value)} className="w-full px-3 py-2 border border-input bg-background rounded" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">False Branch Label</label>
              <input type="text" value={data.falseLabel || 'No'} onChange={(e) => onChange('falseLabel', e.target.value)} className="w-full px-3 py-2 border border-input bg-background rounded" />
            </div>
          </div>
        </div>
      </div>
    )

    function LoopConfig({ data, onChange }: any) {
      return (
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Iterate Over</label>
            <input type="text" value={data.iterateOver || ''} onChange={(e) => onChange('iterateOver', e.target.value)} placeholder="$.items or variable name" className="w-full px-3 py-2 border border-input bg-background rounded font-mono text-sm" />
            <p className="text-xs text-muted-foreground mt-1">JSONPath to array or variable name containing array</p>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Item Variable</label>
              <input type="text" value={data.itemVariable || 'item'} onChange={(e) => onChange('itemVariable', e.target.value)} className="w-full px-3 py-2 border border-input bg-background rounded" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Index Variable</label>
              <input type="text" value={data.indexVariable || 'index'} onChange={(e) => onChange('indexVariable', e.target.value)} className="w-full px-3 py-2 border border-input bg-background rounded" />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Max Iterations</label>
            <input type="number" value={data.maxIterations || 100} onChange={(e) => onChange('maxIterations', parseInt(e.target.value))} min={1} max={10000} className="w-32 px-3 py-2 border border-input bg-background rounded" />
          </div>
          <div>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={data.parallel || false} onChange={(e) => onChange('parallel', e.target.checked)} className="rounded border-input" />
              <span className="text-sm">Run iterations in parallel</span>
            </label>
          </div>
        </div>
      </div>
    )

    function VariableConfig({ data, onChange }: any) {
      return (
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Variable Name</label>
            <input type="text" value={data.name || ''} onChange={(e) => onChange('name', e.target.value)} placeholder="my_variable" className="w-full px-3 py-2 border border-input bg-background rounded" />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Default Value (JSON)</label>
            <textarea value={JSON.stringify(data.value || '', null, 2)} onChange={(e) => { try { onChange('value', JSON.parse(e.target.value)) } catch {} }} className="w-full px-3 py-2 border border-input bg-background rounded font-mono text-sm" rows={4} placeholder='{"key": "value"}' />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Scope</label>
            <select value={data.scope || 'workflow'} onChange={(e) => onChange('scope', e.target.value)} className="w-full px-3 py-2 border border-input bg-background rounded">
              <option value="workflow">Workflow</option>
              <option value="global">Global</option>
              <option value="local">Local</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Type</label>
            <select value={data.type || 'string'} onChange={(e) => onChange('type', e.target.value)} className="w-full px-3 py-2 border border-input bg-background rounded">
              <option value="string">String</option>
              <option value="number">Number</option>
              <option value="boolean">Boolean</option>
              <option value="object">Object</option>
              <option value="array">Array</option>
            </select>
          </div>
        </div>
      </div>
    )

    function TransformConfig({ data, onChange }: any) {
      return (
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Transform Script (JavaScript)</label>
            <textarea value={data.script || ''} onChange={(e) => onChange('script', e.target.value)} placeholder="// Return transformed data&#10;return {&#10;  upper: input.text.toUpperCase(),&#10;  length: input.text.length&#10;}" className="w-full px-3 py-2 border border-input bg-background rounded font-mono text-sm" rows={8} />
            <p className="text-xs text-muted-foreground mt-1">Available: <code className="font-mono bg-muted px-1 rounded">input</code> (input data), <code className="font-mono bg-muted px-1 rounded">$</code> (workflow variables), <code className="font-mono bg-muted px-1 rounded">steps</code> (step outputs)</p>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Inputs</label>
              <input type="text" value={data.inputs?.join(', ') || ''} onChange={(e) => onChange('inputs', e.target.value.split(',').map(s => s.trim()))} placeholder="input1, input2" className="w-full px-3 py-2 border border-input bg-background rounded" />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Outputs</label>
              <input type="text" value={data.outputs?.join(', ') || ''} onChange={(e) => onChange('outputs', e.target.value.split(',').map(s => s.trim()))} placeholder="output1, output2" className="w-full px-3 py-2 border border-input bg-background rounded" />
            </div>
          </div>
        </div>
      </div>
    )

    function NotificationConfig({ data, onChange }: any) {
      return (
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Channel</label>
            <select value={data.channel || 'email'} onChange={(e) => onChange('channel', e.target.value)} className="w-full px-3 py-2 border border-input bg-background rounded">
              <option value="email">Email</option>
              <option value="slack">Slack</option>
              <option value="webhook">Webhook</option>
              <option value="push">Push Notification</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Template</label>
            <textarea value={data.template || ''} onChange={(e) => onChange('template', e.target.value)} placeholder="Task {{workflow_name}} completed with status {{status}}" className="w-full px-3 py-2 border border-input bg-background rounded" rows={4} />
            <p className="text-xs text-muted-foreground mt-1">Use {{variable}} syntax for interpolation</p>
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Recipients (comma-separated)</label>
            <input type="text" value={data.recipients?.join(', ') || ''} onChange={(e) => onChange('recipients', e.target.value.split(',').map(s => s.trim()))} placeholder="user@example.com, team@company.com" className="w-full px-3 py-2 border border-input bg-background rounded" />
          </div>
        </div>
      </div>
    }
  }

  function InputsTab({ node, data, onChange, variables }: any) {
    const availableVars = Object.keys(variables)

    return (
      <div className="space-y-4">
        <h4 className="font-medium">Input Mappings</h4>
        <p className="text-sm text-muted-foreground">Map workflow variables and step outputs to this node's inputs</p>

        <div className="space-y-3">
          {Object.entries(data.inputs || {}).map(([key, value]) => (
            <div key={key} className="flex items-center gap-2 p-3 bg-muted/50 rounded">
              <input type="text" value={key} className="w-32 px-2 py-1 text-sm border border-input bg-background rounded font-mono" disabled />
              <span className="text-muted-foreground">→</span>
              <select
                value={value}
                onChange={(e) => onChange('inputs', { ...data.inputs, [key]: e.target.value })}
                className="flex-1 px-3 py-2 border border-input bg-background rounded"
              >
                <option value="">Select source...</option>
                <optgroup label="Variables">
                  {availableVars.map(v => <option key={v} value={{type: 'variable', name: v}}>${v}</option>)}
                </optgroup>
                <optgroup label="Step Outputs">
                  {nodes.filter((n: any) => n.id !== node.id).map(n => (
                    <option key={n.id} value={{type: 'step', stepId: n.id, path: 'output'}}>{n.data.label || n.id}</option>
                  ))}
                </optgroup>
                <option value={{type: 'static', value: ''}}>Static Value</option>
              </select>
            </div>
          ))}
        </div>

        <button className="px-3 py-2 text-sm border border-input bg-background rounded hover:bg-accent transition-colors">+ Add Input Mapping</button>
      </div>
    )

    function OutputsTab({ node, data, onChange }: any) {
      return (
        <div className="space-y-4">
          <h4 className="font-medium">Output Definitions</h4>
          <p className="text-sm text-muted-foreground">Define what outputs this node produces</p>

          <div className="space-y-3">
            {Object.entries(data.outputs || {}).map(([key, def]) => (
              <div key={key} className="flex items-center gap-2 p-3 bg-muted/50 rounded">
                <input type="text" value={key} className="w-32 px-2 py-1 text-sm border border-input bg-background rounded font-mono" />
                <span className="text-muted-foreground">:</span>
                <select value={def.type || 'string'} className="w-32 px-2 py-1 text-sm border border-input bg-background rounded">
                  <option value="string">String</option>
                  <option value="number">Number</option>
                  <option value="boolean">Boolean</option>
                  <option value="object">Object</option>
                  <option value="array">Array</option>
                </select>
                <input type="text" value={def.description || ''} placeholder="Description" className="flex-1 px-2 py-1 text-sm border border-input bg-background rounded" />
              </div>
            ))}
          </div>
          <button className="px-3 py-2 text-sm border border-input bg-background rounded hover:bg-accent transition-colors">+ Add Output</button>
        </div>
      </div>
    )

    function ConnectionsTab({ node, sourceNodes, targetNodes }: any) {
      return (
        <div className="space-y-4">
          <div>
            <h4 className="font-medium mb-2">Incoming Connections</h4>
            {sourceNodes.length === 0 ? (
              <p className="text-sm text-muted-foreground">No incoming connections</p>
            ) : (
              <ul className="space-y-2">
                {sourceNodes.map((n: any) => (
                  <li key={n.id} className="flex items-center gap-2 p-2 bg-muted/50 rounded">
                    <span className="text-muted-foreground">{n.data.label || n.id}</span>
                    <span className="text-xs text-muted-foreground">→</span>
                    <span className="font-mono text-sm">{node.id}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div>
            <h4 className="font-medium mb-2">Outgoing Connections</h4>
            {targetNodes.length === 0 ? (
              <p className="text-sm text-muted-foreground">No outgoing connections</p>
            ) : (
              <ul className="space-y-2">
                {targetNodes.map((n: any) => (
                  <li key={n.id} className="flex items-center gap-2 p-2 bg-muted/50 rounded">
                    <span className="font-mono text-sm">{node.id}</span>
                    <span className="text-xs text-muted-foreground">→</span>
                    <span className="text-muted-foreground">{n.data.label || n.id}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    }
  }
}