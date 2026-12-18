# Core Types API Reference

Complete reference for VYOM core type definitions.

## ExecutionPlan

```python
@dataclass
class ExecutionPlan:
    id: str
    objective: str
    steps: List[ExecutionStep]
    state: AgentState
    created_at: datetime
    updated_at: datetime
    mode: ExecutionMode
    priority: int
    metadata: Dict[str, Any]
    context: Dict[str, Any]
```

### Properties
| Field | Type | Description |
|-------|------|-------------|
| `id` | str | Unique plan identifier |
| `objective` | str | Natural language objective |
| `steps` | List[ExecutionStep] | Ordered execution steps |
| `state` | AgentState | Current execution state |
| `created_at` | datetime | Creation timestamp |
| `updated_at` | datetime | Last update timestamp |
| `mode` | ExecutionMode | Execution mode |
| `priority` | int | Execution priority (-5 to 5) |
| `metadata` | Dict | Additional metadata |
| `context` | Dict | Runtime context |

### Methods

#### `get_ready_steps() -> List[ExecutionStep]`
Returns steps ready to execute (dependencies met, pending status).

#### `get_parallel_groups() -> Dict[str, List[ExecutionStep]]`
Groups ready steps by `parallel_group` for concurrent execution.

#### `has_pending_steps() -> bool`
Returns True if any steps are pending.

#### `has_failed_steps() -> bool`
Returns True if any steps have failed.

## ExecutionStep

```python
@dataclass
class ExecutionStep:
    id: str
    tool: str
    description: str
    input: Dict[str, Any]
    depends_on: List[str]
    status: StepStatus
    result: Optional[ToolResult]
    retry_count: int
    max_retries: int
    timeout_seconds: int
    requires_approval: bool
    parallel_group: Optional[str]
```

### Properties
| Field | Type | Description |
|-------|------|-------------|
| `id` | str | Unique step identifier |
| `tool` | str | Tool name to execute |
| `description` | str | Human-readable description |
| `input` | Dict | Input parameters for tool |
| `depends_on` | List[str] | Step IDs this step depends on |
| `status` | StepStatus | Current execution status |
| `result` | ToolResult | Execution result |
| `retry_count` | int | Current retry attempt |
| `max_retries` | int | Maximum retry attempts |
| `timeout_seconds` | int | Execution timeout |
| `requires_approval` | bool | Requires human approval |
| `parallel_group` | Optional[str] | Parallel execution group |

## StepStatus

```python
class StepStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"
    SKIPPED = "skipped"
    REQUIRES_APPROVAL = "requires_approval"
```

## ToolSpec

```python
@dataclass
class ToolSpec:
    name: str
    description: str
    permission: ToolPermission
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    version: str = "1.0"
    tags: List[str] = field(default_factory=list)
    requires_approval: bool = False
    timeout_seconds: int = 30
    max_retries: int = 2
    deterministic: bool = False
    examples: List[Dict[str, Any]] = field(default_factory=list)
```

### Properties
| Field | Type | Description |
|-------|------|-------------|
| `name` | str | Unique tool identifier |
| `description` | str | Human-readable description |
| `permission` | ToolPermission | Required permission level |
| `input_schema` | Dict | JSON Schema for input validation |
| `output_schema` | Dict | JSON Schema for output validation |
| `version` | str | Tool version |
| `tags` | List[str] | Categorization tags |
| `requires_approval` | bool | Requires human approval |
| `timeout_seconds` | int | Execution timeout |
| `max_retries` | int | Max retry attempts |
| `deterministic` | bool | Pure function (no side effects) |
| `examples` | List[Dict] | Usage examples |

## ToolPermission

```python
class ToolPermission(Enum):
    COMPUTE = "compute"
    BROWSER = "browser"
    DESKTOP = "desktop"
    FILES = "files"
    NETWORK = "network"
    TERMINAL = "terminal"
    SYSTEM = "system"
```

## ToolResult

```python
@dataclass
class ToolResult:
    tool: str
    status: StepStatus
    output: Any = None
    error: Optional[str] = None
    verification: Optional[Dict[str, Any]] = None
    duration_ms: float = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
```

## ExecutionMode

```python
class ExecutionMode(Enum):
    ULTRA_FAST = "ultra_fast"
    BALANCED = "balanced"
    DEEP_REASONING = "deep_reasoning"
    RESEARCH = "research"
    COMPUTER_USE = "computer_use"
    FULLY_LOCAL = "fully_local"
    COST_OPTIMIZED = "cost_optimized"
```

## AgentState

```python
class AgentState(Enum):
    IDLE = "idle"
    PLANNING = "planning"
    EXECUTING = "executing"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    REQUIRES_APPROVAL = "requires_approval"
```

## ModelCapability

```python
class ModelCapability(Enum):
    TEXT = "text"
    VISION = "vision"
    TOOL_CALLING = "tool_calling"
    STRUCTURED_OUTPUT = "structured_output"
    REASONING = "reasoning"
    CODE = "code"
```

## ModelConfig

```python
@dataclass
class ModelConfig:
    name: str
    provider: str
    capabilities: List[ModelCapability]
    max_tokens: int = 4096
    temperature: float = 0.0
    timeout_seconds: int = 60
    cost_per_1k_input: float = 0.0
    cost_per_1k_output: float = 0.0
    context_window: int = 128000
    supports_streaming: bool = True
    supports_parallel_tool_calls: bool = True
```

## ProviderConfig

```python
@dataclass
class ProviderConfig:
    name: str
    type: str  # openai, anthropic, ollama, vllm, gemini, etc.
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    models: List[ModelConfig] = field(default_factory=list)
    headers: Dict[str, str] = field(default_factory=dict)
    rate_limit_rpm: int = 60
    rate_limit_tpm: int = 100000
```

## ExecutionPlan Methods

### `get_ready_steps() -> List[ExecutionStep]`
Returns steps ready to execute (dependencies satisfied, status=PENDING).

```python
ready = plan.get_ready_steps()
for step in ready:
    await execute_step(step)
```

### `get_parallel_groups() -> Dict[str, List[ExecutionStep]]`
Groups ready steps by `parallel_group` for concurrent execution.

```python
groups = plan.get_parallel_groups()
for group_name, steps in groups.items():
    if len(steps) == 1:
        await execute(steps[0])
    else:
        await asyncio.gather(*[execute(s) for s in steps])
```

### `has_pending_steps() -> bool`
Returns True if any steps are pending.

### `has_failed_steps() -> bool`
Returns True if any steps have failed.

## ToolResult

```python
@dataclass
class ToolResult:
    tool: str
    status: StepStatus
    output: Any = None
    error: Optional[str] = None
    verification: Optional[Dict[str, Any]] = None
    duration_ms: float = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
```

## VerificationResult

```python
@dataclass
class VerificationResult:
    passed: bool
    confidence: float
    evidence: Dict[str, Any]
    issues: List[str]
```

## SecurityPolicy

```python
@dataclass
class SecurityPolicy:
    tool_permissions: Dict[str, ToolPermission] = field(default_factory=dict)
    require_approval_for: List[str] = field(default_factory=list)
    network_allowlist: List[str] = field(default_factory=list)
    network_denylist: List[str] = field(default_factory=list)
    filesystem_roots: List[str] = field(default_factory=list)
    filesystem_denylist: List[str] = field(default_factory=list)
    max_execution_time_seconds: int = 3600
    max_memory_mb: int = 1024
    max_concurrent_tasks: int = 10
    enable_prompt_injection_detection: bool = True
    enable_audit_logging: bool = True
    redact_secrets: bool = True
```

## MemoryEntry

```python
@dataclass
class MemoryEntry:
    id: str
    type: str  # working, episodic, semantic, procedural, preference
    content: Any
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime
    accessed_at: datetime
    access_count: int = 0
    expires_at: Optional[datetime] = None
    tags: List[str] = field(default_factory=list)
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

## RoutingDecision

```python
@dataclass
class RoutingDecision:
    model: ModelConfig
    provider: ProviderConfig
    reasoning: str
    estimated_cost: float
    estimated_latency_ms: int
```

## Graph (Legacy)

```python
class Graph(BaseModel):
    steps: List[Step] = Field(min_length=1, max_length=12)
    
    @model_validator(mode="after")
    def check(self):
        for i, s in enumerate(self.steps):
            if s.tool not in tools or disabled(s.tool):
                raise ValueError("Invalid operation or dependency")
            if len(set(s.needs)) != len(s.needs):
                raise ValueError("Duplicate dependencies")
            if any(j < 0 or j >= i for j in s.needs):
                raise ValueError("Invalid dependency")
        return self
```

## Step (Legacy)

```python
class Step(BaseModel):
    tool: str
    require_text: Optional[str] = None
    each_line: bool = False
    needs: List[int] = Field(default_factory=list, max_length=8)
```

## AgentConfig

```python
@dataclass
class AgentConfig:
    enable_llm_planning: bool = True
    default_mode: ExecutionMode = ExecutionMode.BALANCED
    max_concurrent_steps: int = 4
    step_timeout_seconds: int = 30
    enable_verification: bool = True
    enable_recovery: bool = True
    security_policy: Optional[SecurityPolicy] = None
```

## IntegrationConfig

```python
@dataclass
class IntegrationConfig:
    use_new_planner: bool = True
    use_new_router: bool = True
    fallback_to_legacy: bool = True
```