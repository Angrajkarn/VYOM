# Visual Workflow Builder

The Workflow Builder is a drag-and-drop visual editor for creating reusable automation workflows.

## Overview

The Workflow Builder is a React Flow-based visual editor that allows users to:
- Create workflows by dragging nodes from a palette
- Connect nodes to define execution flow
- Configure node parameters
- Define variables and conditions
- Export/import workflows as JSON
- Convert natural language objectives to workflows

## Architecture

```
WorkflowBuilder
├── WorkflowSidebar (Node Palette)
├── ReactFlow Canvas
│   ├── Nodes (Trigger, Tool, Condition, Loop, Variable, Transform, Notification)
│   ├── Edges (Connections)
│   ├── Background, Controls, MiniMap
├── WorkflowToolbar (Save, Export, Import, Run, Undo/Redo)
├── NodeConfig Panel (Right Sidebar)
└── VariableManager (Bottom Panel)
```

## Node Types

| Type | Icon | Description | Config |
|------|------|-------------|--------|
| **Trigger** | 🌐 | Start workflow | Manual, Schedule, Webhook, Event |
| **Tool** | ⚡ | Execute tool | Tool selection, config, inputs/outputs |
| **Condition** | 🌿 | Branch logic | Expression, true/false labels |
| **Loop** | 🔄 | Iterate over array | Array source, item variable, max iterations |
| **Variable** | 🗄️ | Set variable | Name, value, scope, type |
| **Transform** | 🔧 | Data transform | JS script, inputs/outputs |
| **Notification** | 📧 | Send alert | Channel, template, recipients |
| **Approval** | ✋ | Human review | Pause for approval |
| **Subworkflow** | 📦 | Call workflow | Workflow reference |

## Node Configuration

Each node type has a dedicated configuration panel:

### Trigger Node
```typescript
interface TriggerConfig {
  triggerType: 'manual' | 'schedule' | 'webhook' | 'event';
  // Schedule
  cronExpression?: string;
  timezone?: string;
  // Webhook
  webhookPath?: string;
  webhookSecret?: string;
  // Event
  eventName?: string;
  eventFilter?: string;
}
```

### Tool Node
```typescript
interface ToolConfig {
  toolName: string;
  config: Record<string, any>;
  inputs: Record<string, InputMapping>;
  outputs: Record<string, OutputDefinition>;
}
```

### Condition Node
```typescript
interface ConditionConfig {
  expression: string;  // JSONPath: $.value > 10
  trueLabel: string;   // "Yes"
  falseLabel: string;  // "No"
}
```

### Loop Node
```typescript
interface LoopConfig {
  iterateOver: string;      // JSONPath: $.items
  itemVariable: string;     // "item"
  indexVariable?: string;   // "index"
  maxIterations: number;    // 100
  parallel: boolean;        // false
}
```

### Variable Node
```typescript
interface VariableConfig {
  name: string;
  value: any;
  scope: 'workflow' | 'global' | 'local';
  type: 'string' | 'number' | 'boolean' | 'object' | 'array';
}
```

### Transform Node
```typescript
interface TransformConfig {
  script: string;  // JavaScript: return { upper: input.text.toUpperCase() }
  inputs: string[];  // ['input1', 'input2']
  outputs: string[]; // ['upper', 'length']
}
```

### Notification Node
```typescript
interface NotificationConfig {
  channel: 'email' | 'slack' | 'webhook' | 'push';
  template: string;  // "Task {{workflow_name}} completed with status {{status}}"
  recipients: string[];  // comma-separated
}
```

## Workflow Definition

```typescript
interface WorkflowDefinition {
  id: string;
  name: string;
  description: string;
  version: string;
  trigger: WorkflowTrigger;
  steps: WorkflowStep[];
  variables: Record<string, WorkflowVariable>;
  errorHandlers: ErrorHandler[];
  notifications: Notification[];
  createdAt: string;
  updatedAt: string;
  tags: string[];
}
```

## Connections

Edges represent data flow between nodes:

```typescript
interface WorkflowEdge {
  id: string;
  source: string;      // source node ID
  target: string;      // target node ID
  sourceHandle?: string; // output port
  targetHandle?: string; // input port
  type: 'default' | 'conditional'; // conditional for true/false branches
  animated: boolean;
}
```

### Connection Rules
- Source handles on right, target handles on left
- Tool outputs → Tool inputs
- Condition true/false → separate branches
- Loop body → connected to loop node
- Variables → any input

## Variables

### Scopes
| Scope | Lifetime | Use Case |
|-------|----------|----------|
| `workflow` | Workflow execution | Task-specific data |
| `global` | Across workflows | Shared config, API keys |
| `local` | Single execution | Temporary values |

### Variable References
```json
{
  "type": "variable",
  "name": "COMPANY_LIST",
  "scope": "global"
}
```

In expressions:
```
{{global.COMPANY_LIST}}
{{workflow.company_list}}
{{local.temp_value}}
```

## Execution

### Execution Engine
```typescript
async function executeWorkflow(workflow, inputData) {
  // 1. Resolve trigger
  // 2. Build execution plan (DAG)
  // 3. Execute in topological order
  // 4. Handle parallel groups
  // 5. Evaluate conditions
  // 6. Execute loops
  // 5. Collect outputs
}
```

### Parallel Execution
- Nodes with same `parallelGroup` run concurrently
- Semaphore limits concurrency (default: 4)
- Dependencies respected via `dependsOn`

### Error Handling
```typescript
interface ErrorHandler {
  id: string;
  stepIds: string[];
  type: 'retry' | 'skip' | 'fallback' | 'alert' | 'compensate';
  config: {
    maxRetries?: number;
    fallbackStepId?: string;
    alertChannels?: string[];
    compensationSteps?: string[];
  };
}
```

## Import/Export

### Export
```json
{
  "id": "wf_123",
  "name": "Daily Report",
  "description": "Generate daily sales report",
  "version": "1.0",
  "trigger": { "type": "schedule", "config": { "cronExpression": "0 6 * * *" } },
  "steps": [...],
  "variables": { "OUTPUT_PATH": { "value": "/reports/daily.csv", "scope": "workflow" } },
  "createdAt": "2024-01-15T10:00:00Z"
}
```

### Import
```typescript
async function importWorkflow(json: string) {
  const workflow = JSON.parse(json);
  // Validate schema
  // Check tool availability
  // Register workflow
}
```

## Natural Language to Workflow

```typescript
async function objectiveToWorkflow(objective: string) {
  // 1. Parse objective with LLM
  // 2. Identify required tools
  // 3. Generate DAG
  // 4. Return workflow definition
  
  const prompt = `Convert objective to workflow JSON:
  Objective: "${objective}"
  Available tools: [list]
  Output: WorkflowDefinition schema`;
}
```

## UI Components

### WorkflowSidebar (Node Palette)
- Categorized node list
- Search/filter
- Drag to canvas
- Category expand/collapse

### WorkflowToolbar
- Save/Load/Export/Import
- Run/Pause/Stop
- Undo/Redo
- Zoom controls
- Fit view

### NodeConfig Panel
- Tabbed interface: Config / Inputs / Outputs / Connections
- Real-time validation
- Variable picker
- Expression builder

### VariableManager
- Scope tabs: Workflow / Global / Local
- Add/Edit/Delete
- Type validation
- Scope toggle

## Best Practices

1. **Idempotent steps** - Safe to retry
2. **Explicit dependencies** - Clear `dependsOn`
3. **Handle failures** - Error handlers per step
4. **Use variables** - Avoid hardcoded values
4. **Test incrementally** - Run individual nodes
4. **Document workflows** - Description + tags
4. **Version control** - Export JSON to git

## Conversion: Objective → Workflow

```typescript
async function objectiveToWorkflow(objective: string): Promise<WorkflowDefinition> {
  const prompt = `Convert to workflow JSON:
  Objective: "${objective}"
  Available tools: [tools list]
  Output: WorkflowDefinition schema`;
  
  const response = await llm.complete(prompt);
  return JSON.parse(response);
}
```

## Testing Workflows

```typescript
// Unit test a workflow
async function testWorkflow(workflow, testCases) {
  for (const tc of testCases) {
    const result = await executeWorkflow(workflow, tc.input);
    expect(result.output).toEqual(tc.expected);
  }
}
```

## Migration

```typescript
// v1 → v2 migration
function migrateWorkflowV1toV2(v1: any): WorkflowDefinition {
  return {
    ...v1,
    version: "2.0",
    steps: v1.steps.map(s => ({
      ...s,
      config: migrateStepConfig(s.type, s.config)
    })
  };
}
```