/** VYOM Web App Types */

export interface ToolManifest {
  name: string
  description: string
  permission: 'compute' | 'browser' | 'desktop' | 'files' | 'network' | 'terminal' | 'system'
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

export interface ExecutionStep {
  id: string
  tool: string
  description: string
  input: Record<string, any>
  depends_on: string[]
  status: StepStatus
  result?: ToolResult
  retry_count: number
  max_retries: number
  timeout_seconds: number
  requires_approval: boolean
  parallel_group?: string
}

export type StepStatus =
  | 'pending'
  | 'running'
  | 'completed'
  | 'failed'
  | 'blocked'
  | 'skipped'
  | 'requires_approval'

export interface ToolResult {
  tool: string
  status: StepStatus
  output?: any
  error?: string
  verification?: Record<string, any>
  duration_ms: number
  metadata: Record<string, any>
}

export interface ExecutionPlan {
  id: string
  objective: string
  steps: ExecutionStep[]
  state: AgentState
  created_at: string
  updated_at: string
  mode: ExecutionMode
  priority: number
  metadata: Record<string, any>
  context: Record<string, any>
}

export type AgentState =
  | 'idle'
  | 'planning'
  | 'executing'
  | 'paused'
  | 'completed'
  | 'failed'
  | 'requires_approval'

export type ExecutionMode =
  | 'ultra_fast'
  | 'balanced'
  | 'deep_reasoning'
  | 'research'
  | 'computer_use'
  | 'fully_local'
  | 'cost_optimized'

export interface Task {
  id: string
  goal: string
  source: string
  plan: ExecutionPlan
  state: AgentState
  created_at: string
  outputs: Record<string, any>
  events: TaskEvent[]
}

export interface TaskEvent {
  at: number
  message: string
}

export interface WorkflowDefinition {
  id: string
  name: string
  description: string
  version: string
  trigger: Record<string, any>
  steps: Record<string, any>[]
  variables: Record<string, any>
  error_handlers: Record<string, any>[]
  notifications: Record<string, any>[]
  created_at: string
  updated_at: string
  tags: string[]
}

export interface MemoryEntry {
  id: string
  type: 'working' | 'episodic' | 'semantic' | 'procedural' | 'preference' | 'app_state'
  content: any
  embedding?: number[]
  metadata: Record<string, any>
  created_at: string
  accessed_at: string
  access_count: number
  expires_at?: string
  tags: string[]
}

export interface ModelMetrics {
  total_calls: number
  success_rate: number
  avg_latency_ms: number
  total_cost: number
  total_tokens: number
}

export interface WebSocketMessage {
  type: 'plan_update' | 'step_update' | 'task_event' | 'approval_request' | 'metrics_update'
  payload: any
}