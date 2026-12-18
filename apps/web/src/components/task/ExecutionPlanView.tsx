'use client'

import { useState, useCallback, useMemo } from 'react'
import {
  ChevronRight, ChevronLeft, Eye, CheckCircle, AlertCircle,
  Clock, Loader2, Zap, Download
} from 'lucide-react'
import { clsx } from 'clsx'
import { ReactFlow, Node, Edge, addEdge, Background, Controls, MiniMap, Panel } from 'reactflow'
import 'reactflow/dist/style.css'

export function ExecutionPlanView({ plan, onBack, onDetail }: { plan: any; onBack: () => void; onDetail: () => void }) {
  const [reactFlowInstance, setReactFlowInstance] = useState<any>(null)
  const [selectedNode, setSelectedNode] = useState<Node | null>(null)

  const nodes = useMemo(() => plan.steps.map((step: any, index: number) => ({
    id: step.id,
    type: 'stepNode',
    position: { x: (index % 3) * 280, y: Math.floor(index / 3) * 180 },
    data: { step, index },
  })), [plan.steps])

  const edges = useMemo(() => {
    const edges: Edge[] = []
    plan.steps.forEach((step: any, index: number) => {
      step.depends_on?.forEach((depId: string) => {
        edges.push({
          id: `${depId}-${step.id}`,
          source: depId,
          target: step.id,
          type: 'smoothstep',
          animated: true,
        })
      })
    })
    return edges
  }, [plan.steps])

  const onConnect = useCallback((params: any) => setEdges((eds) => addEdge(params, eds)), [])

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed': return 'bg-green-500'
      case 'running': return 'bg-blue-500 animate-pulse'
      case 'failed': return 'bg-red-500'
      case 'requires_approval': return 'bg-yellow-500'
      default: return 'bg-gray-400'
    }
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed': return <CheckCircle className="w-4 h-4 text-green-500" />
      case 'running': return <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />
      case 'failed': return <AlertCircle className="w-4 h-4 text-red-500" />
      case 'requires_approval': return <Zap className="w-4 h-4 text-yellow-500" />
      default: return <Clock className="w-4 h-4 text-gray-400" />
    }
  }

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b border-border bg-card">
        <div className="flex items-center gap-4">
          <button onClick={onBack} className="p-2 rounded-lg hover:bg-accent transition-colors">
            <ChevronLeft className="w-5 h-5" />
          </button>
          <div>
            <h2 className="text-xl font-semibold text-foreground">{plan.objective}</h2>
            <p className="text-sm text-muted-foreground">{plan.mode} • {plan.steps.length} steps</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button className="p-2 rounded-lg hover:bg-accent transition-colors" title="Download plan">
            <Download className="w-4 h-4" />
          </button>
          <button onClick={onDetail} className="px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 transition-colors">
            <Eye className="w-4 h-4 mr-2" />
            View Details
          </button>
        </div>
      </div>

      {/* Graph */}
      <div className="flex-1 relative overflow-hidden">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onConnect={onConnect}
          onNodeClick={(_, node) => setSelectedNode(node)}
          onPaneClick={() => setSelectedNode(null)}
          fitView
          connectionMode={'loose'}
          defaultViewport={{ x: 0, y: 0, zoom: 1 }}
        >
          <Background />
          <Controls />
          <MiniMap />
          <Panel position="top-left">
            <div className="p-2 bg-card border border-border rounded-lg shadow-lg">
              <h4 className="font-medium mb-2">Legend</h4>
              <div className="space-y-1 text-sm">
                <div className="flex items-center gap-2"><div className="w-3 h-3 rounded-full bg-green-500" /> Completed</div>
                <div className="flex items-center gap-2"><div className="w-3 h-3 rounded-full bg-blue-500 animate-pulse" /> Running</div>
                <div className="flex items-center gap-2"><div className="w-3 h-3 rounded-full bg-red-500" /> Failed</div>
                <div className="flex items-center gap-2"><div className="w-3 h-3 rounded-full bg-yellow-500" /> Needs Approval</div>
                <div className="flex items-center gap-2"><div className="w-3 h-3 rounded-full bg-gray-400" /> Pending</div>
              </div>
            </div>
          </Panel>
        </ReactFlow>

        {/* Node Details Panel */}
        {selectedNode && (
          <Panel position="right">
            <div className="w-80 p-4 bg-card border-l border-border overflow-y-auto">
              <h3 className="font-semibold mb-3">{selectedNode.data.step.tool}</h3>
              <p className="text-sm text-muted-foreground mb-4">{selectedNode.data.step.description}</p>

              <div className="space-y-3">
                <div>
                  <label className="text-xs text-muted-foreground">Status</label>
                  <div className="flex items-center gap-2">
                    <div className={`w-3 h-3 rounded-full ${getStatusColor(selectedNode.data.step.status)}`} />
                    <span className="capitalize">{selectedNode.data.step.status.replace('_', ' ')}</span>
                  </div>
                </div>

                {selectedNode.data.step.depends_on.length > 0 && (
                  <div>
                    <label className="text-xs text-muted-foreground">Depends on</label>
                    <div className="flex flex-wrap gap-1">
                      {selectedNode.data.step.depends_on.map((dep: string) => (
                        <span key={dep} className="px-2 py-1 text-xs bg-muted rounded">{dep}</span>
                      ))}
                    </div>
                  </div>
                )}

                <div>
                  <label className="text-xs text-muted-foreground">Parallel Group</label>
                  <span className="text-sm">{selectedNode.data.step.parallel_group || 'none'}</span>
                </div>

                {selectedNode.data.step.result && (
                  <div>
                    <label className="text-xs text-muted-foreground">Result</label>
                    <pre className="text-xs bg-muted p-2 rounded overflow-auto max-h-40">
                      {JSON.stringify(selectedNode.data.step.result, null, 2)}
                    </pre>
                  </div>
                )}
              </div>
            </div>
          </Panel>
        )}
      </div>

      {/* Bottom Toolbar */}
      <div className="flex items-center justify-between p-4 border-t border-border bg-card">
        <div className="flex items-center gap-4 text-sm text-muted-foreground">
          <span>{plan.steps.filter((s: any) => s.status === 'completed').length}/{plan.steps.length} completed</span>
          {plan.steps.some((s: any) => s.status === 'running') && (
            <span className="flex items-center gap-1 text-blue-500">
              <Loader2 className="w-3 h-3 animate-spin" /> Running...
            </span>
          )}
          {plan.steps.some((s: any) => s.status === 'failed') && (
            <span className="text-red-500">Some steps failed</span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button className="px-4 py-2 rounded-lg border border-input bg-background hover:bg-accent transition-colors">
            <RotateCw className="w-4 h-4 mr-2" />
            Re-run
          </button>
        </div>
      </div>
    </div>
  )
}