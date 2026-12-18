# Workflow Engine API Reference

Complete reference for VYOM's workflow engine with durable execution.

## WorkflowEngine

Main workflow execution engine with durable execution via Temporal.

```python
from packages.workflow_engine import WorkflowEngine, WorkflowDefinition

engine = WorkflowEngine()
await engine.initialize()

# Register workflow
await engine.register_workflow(workflow_def)

# Execute
run = await engine.execute_workflow(workflow_id, input_data)
```

## WorkflowDefinition

```python
@dataclass
class WorkflowDefinition:
    id: str
    name: str
    description: str
    version: str = "1.0"
    trigger: Dict[str, Any] = field(default_factory=dict)
    steps: List[Dict[str, Any]] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    error_handlers: List[Dict[str, Any]] = field(default_factory=list)
    notifications: List[Dict[str, Any]] = field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    tags: List[str] = field(default_factory=list)
```

## Workflow Step Definition

```python
{
    "id": "step_1",
    "type": "tool",  # tool, condition, loop, parallel, variable, transform, notification, approval, subworkflow
    "label": "Step Label",
    "tool": "tool_name",  # For tool type
    "config": {},  # Node-specific configuration
    "inputs": {},  # Input mappings
    "outputs": {},  # Output definitions
    "depends_on": [],  # Step IDs this depends on
    "error_handler": "handler_id",  # Optional error handler reference
    "retry_policy": {
        "max_retries": 3,
        "base_delay_ms": 500,
        "max_delay_ms": 30000,
        "backoff_multiplier": 2,
        "retryable_errors": ["timeout", "network"]
    },
    "timeout_seconds": 30,
    "requires_approval": false,
}
```

## Node Types

| Type | Description | Config Fields |
|------|-------------|---------------|
| `trigger` | Workflow entry point | `triggerType`, `config` |
| `tool` | Execute a tool | `toolName`, `config`, `inputs`, `outputs` |
| `condition` | Branch logic | `expression`, `trueLabel`, `falseLabel` |
| `loop` | Iterate over array | `iterateOver`, `itemVariable`, `maxIterations` |
| `parallel` | Parallel execution | `branches` |
| `variable` | Set/get variable | `name`, `value`, `scope` |
| `transform` | Data transformation | `script`, `inputs`, `outputs` |
| `notification` | Send notification | `channel`, `template`, `recipients` |
| `approval` | Human approval | `message`, `approvers` |
| `subworkflow` | Call another workflow | `workflowId`, `inputMapping` |

## Trigger Configuration

```json
{
  "trigger": {
    "type": "schedule",  // schedule, webhook, event, manual, file_watch, api_poll
    "config": {
      "cronExpression": "0 6 * * *",
      "timezone": "UTC"
    }
  }
}
```

### Trigger Types

| Type | Config Fields |
|------|---------------|
| `schedule` | `cronExpression`, `timezone` |
| `webhook` | `path`, `secret`, `allowedIPs` |
| `event` | `eventName`, `filterExpression`, `debounceMs` |
| `manual` | - |
| `file_watch` | `paths`, `events` |
| `api_poll` | `url`, `method`, `intervalMs`, `headers` |

## Workflow Variables

```python
{
  "variables": {
    "COMPANY_LIST": {
      "value": ["OpenAI", "Anthropic", "Google"],
      "scope": "global",
      "type": "array",
      "description": "Companies to research"
    },
    "OUTPUT_PATH": {
      "value": "/workspace/reports",
      "scope": "workflow",
      "type": "string"
    }
  }
}
```

### Variable Scopes
- `workflow` - Scoped to workflow execution
- `global` - Shared across all workflows
- `local` - Single execution only

### Variable References
```json
{
  "variable": {
    "type": "variable",
    "name": "COMPANY_LIST",
    "scope": "global"
  }
}
```

## Error Handlers

```json
{
  "errorHandlers": [
    {
      "id": "retry_handler",
      "stepIds": ["step_1", "step_2"],
      "type": "retry",
      "config": {
        "maxRetries": 3,
        "baseDelayMs": 500,
        "maxDelayMs": 30000,
        "backoffMultiplier": 2
      }
    },
    {
      "id": "fallback_handler",
      "stepIds": ["webhook_call"],
      "type": "fallback",
      "config": {
        "fallbackStepId": "fallback_step"
      }
    }
  ]
}
```

## Notifications

```json
{
  "notifications": [
    {
      "trigger": "on_complete",
      "channels": ["email", "slack"],
      "template": "Workflow {{workflow_name}} completed with status {{status}}",
      "recipients": ["team@example.com"]
    },
    {
      "trigger": "on_failure",
      "channels": ["slack", "pagerduty"],
      "template": "Workflow {{workflow_name}} failed: {{error}}",
      "recipients": ["oncall@example.com"]
    }
  ]
}
```

## Workflow Engine Methods

### `initialize()`
Initialize the workflow engine and connect to Temporal.

### `register_workflow(definition: WorkflowDefinition)`
Register a workflow definition.

### `execute_workflow(workflow_id, input_data) -> WorkflowRun`
Execute a workflow and return run info.

```python
run = await engine.execute_workflow("daily-report", {"date": "2024-01-15"})
```

### `get_workflow(workflow_id) -> WorkflowDefinition`
Get workflow definition by ID.

### `list_workflows() -> List[WorkflowDefinition]`
List all registered workflows.

### `get_run(run_id) -> WorkflowRun`
Get workflow run status and results.

### `cancel_run(run_id)`
Cancel a running workflow.

### `retry_run(run_id) -> WorkflowRun`
Retry a failed workflow run.

## WorkflowRun

```python
@dataclass
class WorkflowRun:
    id: str
    workflow_id: str
    trigger_id: str
    trigger_type: TriggerType
    status: WorkflowStatus
    input_data: Dict[str, Any]
    output_data: Optional[Dict[str, Any]]
    error: Optional[str]
    started_at: float
    completed_at: Optional[float]
    duration_ms: float
    plan_id: Optional[str]
    retry_count: int
```

### WorkflowStatus
```python
class WorkflowStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
```

## Temporal Integration

The workflow engine uses Temporal for durable execution:

```python
from temporalio import workflow, activity

@workflow.defn
class VyomWorkflow:
    @workflow.run
    async def run(self, input_data: Dict) -> Dict:
        # Execute workflow steps
        for step in self.steps:
            result = await workflow.execute_activity(
                execute_step, step, input_data,
                start_to_close_timeout=timedelta(minutes=10),
                retry_policy=RetryPolicy(maximum_attempts=3)
            )
        return {"status": "completed", "outputs": results}
```

### Activity Definition
```python
@activity.defn
async def execute_step(step: Dict, input_data: Dict) -> Dict:
    # Execute tool step
    result = await tool_executor(step, input_data)
    return result
```

## Workflow Compiler

Convert natural language to workflow:

```python
from packages.workflow_engine import WorkflowCompiler

compiler = WorkflowCompiler()

workflow = await compiler.compile(
    objective="Research companies and export CSV",
    available_tools=tool_manifests,
)
```

### Natural Language to Workflow
```python
objective = "Research AI companies, extract funding data, save as CSV"

# Generates:
{
  "name": "AI Company Research",
  "trigger": {"type": "manual"},
  "steps": [
    {"id": "s1", "type": "tool", "tool": "research", "config": {"query": "AI companies funding"}},
    {"id": "s2", "type": "tool", "tool": "extract", "depends_on": ["s1"], "config": {"selector": ".funding"}},
    {"id": "s3", "type": "tool", "tool": "file", "depends_on": ["s2"], "config": {"path": "funding.csv"}}
  ]
}
```

## Workflow Visualization

React Flow integration for visual editing:

```tsx
import ReactFlow from 'reactflow';
import { Position, MarkerType } from 'reactflow';

<ReactFlow
  nodes={nodes}
  edges={edges}
  onNodesChange={onNodesChange}
  onEdgesChange={onEdgesChange}
  onConnect={onConnect}
  nodeTypes={{
    tool: ToolNode,
    condition: ConditionNode,
    loop: LoopNode,
  }}
  edgeTypes={{
    conditional: ConditionalEdge,
  }}
/>
```

## Workflow Versioning

```json
{
  "id": "wf_123",
  "name": "Daily Report",
  "version": "2.1",
  "previous_versions": ["1.0", "1.1", "2.0"],
  "migration_notes": "Added parallel processing for research steps"
}
```

## Workflow Templates

```python
TEMPLATES = {
  "daily_report": {
    "name": "Daily Report",
    "trigger": {"type": "schedule", "config": {"cronExpression": "0 6 * * *"}},
    "steps": [...]
  },
  "web_research": {
    "name": "Web Research",
    "trigger": {"type": "manual"},
    "steps": [...]
  },
  "data_pipeline": {
    "name": "Data Pipeline",
    "trigger": {"type": "schedule", "config": {"cronExpression": "0 2 * * *"}},
    "steps": [...]
  }
}
```

## Best Practices

1. **Idempotent steps** - Safe to retry
2. **Explicit dependencies** - Clear `depends_on`
3. **Handle failures** - Error handlers per step
4. **Use variables** - Avoid hardcoded values
5. **Test incrementally** - Test nodes individually
6. **Version workflows** - Track changes