'use client'

import { useState, useCallback, useMemo } from 'react'
import {
  ReactFlow,
  Node,
  Edge,
  addEdge,
  Connection,
  Background,
  Controls,
  MiniMap,
  Panel,
  useNodesState,
  useEdgesState,
  Handle,
  Position,
  NodeTypes,
  EdgeTypes,
} from 'reactflow'
import 'reactflow/dist/style.css'
import {
  Plus, Trash2, Settings, Play, Zap, Database, GitBranch,
  Clock, Globe, Mail, FileText, ChevronDown, ChevronRight,
  X, Save, Download, Upload, Undo2, Redo2
} from 'lucide-react'
import { clsx } from 'clsx'
import { WorkflowNode, WorkflowEdge, ToolNodeData, ConditionNodeData, LoopNodeData, TriggerNodeData } from '@/types/workflow'
import { WorkflowNodeComponent } from './WorkflowNodeComponent'
import { WorkflowSidebar } from './WorkflowSidebar'
import { WorkflowToolbar } from './WorkflowToolbar'
import { VariableManager } from './VariableManager'

const NODE_TYPES: NodeTypes = {
  trigger: WorkflowNodeComponent,
  tool: WorkflowNodeComponent,
  condition: WorkflowNodeComponent,
  loop: WorkflowNodeComponent,
  variable: WorkflowNodeComponent,
  transform: WorkflowNodeComponent,
  notification: WorkflowNodeComponent,
}

const EDGE_TYPES: EdgeTypes = {
  default: 'default',
  conditional: 'conditional',
}

export function WorkflowBuilder() {
  const [nodes, setNodes, onNodesChange] = useNodesState([])
  const [edges, setEdges, onEdgesChange] = useEdgesState([])
  const [selectedNode, setSelectedNode] = useState<Node | null>(null)
  const [viewport, setViewport] = useState({ x: 0, y: 0, zoom: 1 })
  const [sidebarOpen, setSidebarOpen] = useState('nodes')
  const [variables, setVariables] = useState<Record<string, any>>({})
  const [workflowName, setWorkflowName] = useState('Untitled Workflow')
  const [isRunning, setIsRunning] = useState(false)
  const [history, setHistory] = useState<{nodes: Node[], edges: Edge[]}[]>([])
  const [historyIndex, setHistoryIndex] = useState(-1)

  const onConnect = useCallback((params: Connection) => setEdges((eds) => addEdge(params, eds)), [])

  const addNode = useCallback((type: string, position: {x: number, y: number}) => {
    const newNode: Node = {
      id: `${type}-${Date.now()}`,
      type,
      position,
      data: getDefaultNodeData(type),
    }
    setNodes((nds) => {
      const newNodes = [...nds, newNode]
      saveHistory(newNodes, edges)
      return newNodes
    })
  }, [edges])

  const deleteNode = useCallback((nodeId: string) => {
    setNodes((nds) => {
      const newNodes = nds.filter((n) => n.id !== nodeId)
      saveHistory(newNodes, edges.filter((e) => e.source !== nodeId && e.target !== nodeId))
      return newNodes
    })
    setEdges((eds) => eds.filter((e) => e.source !== nodeId && e.target !== nodeId))
  }, [edges])

  const saveHistory = useCallback((newNodes: Node[], newEdges: Edge[]) => {
    setHistory((prev) => {
      const newHistory = prev.slice(0, historyIndex + 1)
      newHistory.push({ nodes: newNodes, edges: newEdges })
      return newHistory.slice(-50)
    })
    setHistoryIndex((prev) => prev + 1)
  }, [historyIndex])

  const undo = useCallback(() => {
    if (historyIndex > 0) {
      const prev = history[historyIndex - 1]
      setNodes(prev.nodes)
      setEdges(prev.edges)
      setHistoryIndex((i) => i - 1)
    }
  }, [history, historyIndex])

  const redo = useCallback(() => {
    if (historyIndex < history.length - 1) {
      const next = history[historyIndex + 1]
      setNodes(next.nodes)
      setEdges(next.edges)
      setHistoryIndex((i) => i + 1)
    }
  }, [history, historyIndex])

  const runWorkflow = useCallback(async () => {
    setIsRunning(true)
    // TODO: Execute workflow via API
    await new Promise(r => setTimeout(r, 2000))
    setIsRunning(false)
  }, [])

  const exportWorkflow = useCallback(() => {
    const data = { name: workflowName, nodes, edges, variables }
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${workflowName.replace(/\s+/g, '_')}.json`
    a.click()
  }, [workflowName, nodes, edges, variables])

  const importWorkflow = useCallback((file: File) => {
    const reader = new FileReader()
    reader.onload = (e) => {
      try {
        const data = JSON.parse(e.target?.result as string)
        if (data.nodes && data.edges) {
          setNodes(data.nodes)
          setEdges(data.edges)
          setVariables(data.variables || {})
          setWorkflowName(data.name || 'Imported Workflow')
        }
      } catch {
        alert('Invalid workflow file')
      }
    }
    reader.readAsText(file)
  }, [])

  return (
    <div className="flex flex-col h-full bg-background">
      <WorkflowToolbar
        workflowName={workflowName}
        setWorkflowName={setWorkflowName}
        onRun={runWorkflow}
        isRunning={isRunning}
        onExport={exportWorkflow}
        onImport={importWorkflow}
        onUndo={undo}
        onRedo={redo}
        canUndo={historyIndex > 0}
        canRedo={historyIndex < history.length - 1}
      />

      <div className="flex-1 flex relative">
        {/* Left Sidebar - Node Palette */}
        <WorkflowSidebar
          open={sidebarOpen === 'nodes'}
          onClose={() => setSidebarOpen(null)}
          onAddNode={addNode}
        />

        {/* Main Canvas */}
        <div className="flex-1 relative">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            onNodeClick={(_, node) => setSelectedNode(node)}
            onPaneClick={() => setSelectedNode(null)}
            nodeTypes={NODE_TYPES}
            edgeTypes={EDGE_TYPES}
            fitView
            connectionMode="loose"
            defaultViewport={{ x: 0, y: 0, zoom: 1 }}
            onViewportChange={setViewport}
          >
            <Background />
            <Controls />
            <MiniMap />
            <Panel position="top-left">
              <div className="p-2 bg-card border border-border rounded-lg shadow-lg">
                <h4 className="font-medium mb-2">Node Palette</h4>
                <div className="space-y-1 text-sm">
                  <div className="flex items-center gap-2"><Zap className="w-4 h-4 text-green-500" /> Tool</div>
                  <div className="flex items-center gap-2"><GitBranch className="w-4 h-4 text-blue-500" /> Condition</div>
                  <div className="flex items-center gap-2"><Clock className="w-4 h-4 text-yellow-500" /> Loop</div>
                  <div className="flex items-center gap-2"><Database className="w-4 h-4 text-purple-500" /> Variable</div>
                  <div className="flex items-center gap-2"><Globe className="w-4 h-4 text-orange-500" /> Trigger</div>
                </div>
              </div>
            </Panel>
          </ReactFlow>

          {/* Node Details Panel */}
          {selectedNode && (
            <Panel position="right">
              <div className="w-80 p-4 bg-card border-l border-border overflow-y-auto">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="font-semibold">{selectedNode.data.label || selectedNode.type}</h3>
                  <button onClick={() => setSelectedNode(null)} className="p-1 hover:bg-accent rounded">
                    <X className="w-4 h-4" />
                  </button>
                </div>
                <WorkflowNodeConfig
                  node={selectedNode}
                  nodes={nodes}
                  edges={edges}
                  variables={variables}
                  onUpdate={(data) => setNodes((nds) => nds.map((n) => n.id === selectedNode.id ? { ...n, data: { ...n.data, ...data } } : n))}
                  onDelete={() => deleteNode(selectedNode.id)}
                />
              </div>
            </Panel>
          )}

          {/* Variable Manager Panel */}
          <Panel position="bottom">
            <VariableManager variables={variables} onChange={setVariables} />
          </Panel>
        </div>

        {/* Right Sidebar - Properties/Variables */}
        <aside className={`w-80 bg-card border-l border-border transition-all duration-300 ${sidebarOpen ? 'block' : 'hidden'}`}>
          {sidebarOpen === 'variables' && <VariableManager variables={variables} onChange={setVariables} />}
          {sidebarOpen === 'settings' && <WorkflowSettings />}
        </aside>
      </div>
    </div>
  )
}

function getDefaultNodeData(type: string) {
  const defaults: Record<string, any> = {
    trigger: { label: 'Trigger', triggerType: 'manual', config: {} },
    tool: { label: 'Tool', toolName: '', config: {}, inputs: {}, outputs: {} },
    condition: { label: 'Condition', expression: '', trueLabel: 'Yes', falseLabel: 'No' },
    loop: { label: 'Loop', iterateOver: '', itemVariable: 'item', maxIterations: 100 },
    variable: { label: 'Variable', name: '', value: '', scope: 'workflow' },
    transform: { label: 'Transform', script: '', inputs: [], outputs: [] },
    notification: { label: 'Notify', channel: 'email', template: '', recipients: [] },
  }
  return defaults[type] || {}
}