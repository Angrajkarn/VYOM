# Agent Core API Reference

Complete reference for VYOM's AgentCore orchestration layer.

## AgentCore

Main orchestration class integrating planner, router, tools, and execution.

```python
from packages.agent_core import AgentCore, AgentConfig, create_agent_core
from packages.shared.types import ToolSpec, ToolPermission, ExecutionMode, AgentState

agent = create_agent_core(
    tools=tools_dict,
    config=AgentConfig(
        enable_llm_planning=True,
        default_mode=ExecutionMode.BALANCED,
        max_concurrent_steps=4,
    )
)
await agent.initialize()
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

## AgentCore Methods

### `initialize()`
Initializes all components (model router, planner, etc.).

```python
await agent.initialize()
```

### `close()`
Cleanup resources.

```python
await agent.close()
```

### `create_plan(objective, source, mode, context) -> ExecutionPlan`
Creates an execution plan for the objective.

```python
plan = await agent.create_plan(
    objective="Research AI companies and export CSV",
    source="Company list...",
    mode=ExecutionMode.RESEARCH,
    context={"user_id": "user123"}
)
```

### `execute_plan(plan, tool_executor, verifier, recovery, progress_callback) -> ExecutionPlan`
Executes a plan with full orchestration.

```python
async def my_executor(step, plan):
    # Execute tool, return ToolResult
    pass

async def my_verifier(step, result, plan):
    # Return VerificationResult
    pass

async def my_recovery(step, plan, error, context):
    # Return RecoveryResult
    pass

async def progress_callback(plan):
    # Called after each step group
    pass

result_plan = await agent.execute_plan(
    plan=plan,
    tool_executor=my_executor,
    verifier=my_verifier,
    recovery=my_recovery,
    progress_callback=progress_callback
)
```

### `_execute_step(step, plan, tool_executor, verifier, recovery, progress_callback)`
Internal method for single step execution with retries and verification.

### `get_plan(plan_id) -> Optional[ExecutionPlan]`
Get running plan by ID.

### `get_all_plans() -> List[ExecutionPlan]`
Get all currently running plans.

### `get_tool_manifests() -> List[ToolManifest]`
Get tool manifests for API exposure.

### `get_model_metrics() -> Dict[str, Dict]`
Get model router metrics.

```python
{
    "gpt-4o-mini": {
        "total_calls": 150,
        "success_rate": 0.99,
        "avg_latency_ms": 1200,
        "total_cost": 0.45,
        "total_tokens": 500000
    }
}
```

### `get_available_models() -> List[Dict]`
List all available models with capabilities and metrics.

```python
[
    {
        "name": "gpt-4o-mini",
        "provider": "openai",
        "capabilities": ["text", "tool_calling", "vision"],
        "context_window": 128000,
        "cost_per_1k_input": 0.00015,
        "metrics": {"total_calls": 150, "success_rate": 0.99}
    }
]
```

## Factory Function

```python
def create_agent_core(
    tools: Dict[str, ToolSpec],
    config: Optional[AgentConfig] = None,
    model_router: Optional[ModelRouter] = None,
) -> AgentCore:
    """Factory function to create agent core with defaults."""
    return AgentCore(tools=tools, config=config, model_router=model_router)
```

## VYOMIntegration

Bridge between new AgentCore and existing VYOM runtime.

```python
from packages.agent_core.integration import VYOMIntegration, IntegrationConfig, create_integration
from packages.runtime import Store

integration = await create_integration(store)
```

### Methods

```python
class VYOMIntegration:
    async def initialize(self):
        """Initialize agent core with legacy tools."""
    
    async def close(self):
        """Cleanup."""
    
    async def create_plan_from_legacy(
        self,
        goal: str,
        source: str = "",
        mode: str = "balanced",
        graph: Optional[Graph] = None
    ) -> ExecutionPlan:
        """Create plan using new planner, with legacy fallback."""
    
    async def execute_plan_with_store(
        self,
        plan: ExecutionPlan,
        task_id: str,
    ) -> ExecutionPlan:
        """Execute plan using legacy store for persistence."""
```

## Usage Example

```python
from packages.agent_core import create_agent_core
from packages.shared.types import ToolSpec, ToolPermission, ExecutionMode
from packages.model_router import create_router_from_env

# Define tools
tools = {
    "count": ToolSpec(
        name="count",
        description="Count words, lines, characters",
        permission=ToolPermission.COMPUTE,
        input_schema={"type": "object"},
        output_schema={"type": "object"},
        deterministic=True,
    ),
    "research": ToolSpec(
        name="research",
        description="Research approved URLs",
        permission=ToolPermission.NETWORK,
        input_schema={"type": "object", "properties": {"urls": {"type": "array"}}},
        output_schema={"type": "object"},
    ),
}

# Create agent
router = create_router_from_env()
agent = create_agent_core(tools=tools, model_router=router)
await agent.initialize()

# Create and execute plan
plan = await agent.create_plan(
    objective="Research AI companies and export CSV",
    source="Company list...",
    mode=ExecutionMode.RESEARCH,
)

result = await agent.execute_plan(
    plan=plan,
    tool_executor=my_executor,
    verifier=my_verifier,
    recovery=my_recovery,
)

await agent.close()
```