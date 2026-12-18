# Planner API Reference

## StructuredPlanner

Main planning interface combining local compilation and LLM fallback.

```python
from packages.planner import StructuredPlanner, LocalCompiler
from packages.shared.types import ToolSpec, ToolPermission, ExecutionMode
from packages.model_router import ModelRouter

planner = StructuredPlanner(
    available_tools=tools,
    model_router=model_router,
    config=PlannerConfig()
)
```

### Methods

#### `plan(request: PlannerRequest) -> ExecutionPlan`
Main planning entry point.

```python
request = PlannerRequest(
    objective="Research companies and export CSV",
    source="Company list...",
    available_tools=tool_manifests,
    mode=ExecutionMode.BALANCED,
    constraints={},
    context={}
)

plan = await planner.plan(request)
```

### PlannerRequest

```python
@dataclass
class PlannerRequest:
    objective: str
    source: str = ""
    available_tools: List[ToolManifest]
    mode: Literal["ultra_fast", "balanced", "deep_reasoning", "research", "computer_use", "fully_local", "cost_optimized"] = "balanced"
    constraints: Dict[str, Any] = field(default_factory=dict)
    context: Dict[str, Any] = field(default_factory=dict)
```

### PlannerConfig

```python
@dataclass
class PlannerConfig:
    enable_llm_fallback: bool = True
    llm_timeout_seconds: int = 25
    max_plan_steps: int = 12
    require_approval_for_network: bool = True
```

## LocalCompiler

Fast deterministic planner using keyword matching.

```python
compiler = LocalCompiler(available_tools=tools)

plan = compiler.compile("deduplicate then sort and count")
# Returns ExecutionPlan or None
```

### Patterns

```python
PATTERNS = [
    (r"\b(dedup|unique|remove duplicates)\b", "deduplicate", ...),
    (r"\b(sort|alphabetize)\b", "sort", ...),
    (r"\b(count|stats)\b", "count", ...),
    (r"\b(keywords|frequen|top words)\b", "keywords", ...),
    (r"\b(research|search)\b", "research", ...),
    (r"\b(snapshot|a11y)\b", "snapshot", ...),
    # ... more patterns
]
```

### Methods

#### `compile(objective: str, source: str = "") -> Optional[ExecutionPlan]`
Compiles objective into ExecutionPlan using keyword matching.

Returns None if objective cannot be fully compiled locally.

### Dependencies

- Splits objective by "then" or "→" for sequential stages
- Multiple tools in same stage → parallel_group
- Stage N depends on all steps from stage N-1

## StructuredPlanner Methods

### `_needs_llm_planning(request, local_plan) -> bool`
Determines if LLM planning needed:
- Deep reasoning mode always uses LLM
- Local plan exceeds max steps
- Unrecognized operations in objective

### `_plan_with_llm(request, manifests) -> Optional[ExecutionPlan]`
Generates plan using LLM with structured output.

### `_build_planning_prompt(request, manifests) -> str`
Builds structured prompt with tool schemas and examples.

### `_parse_llm_response(response, request) -> ExecutionPlan`
Parses and validates LLM response into ExecutionPlan.

### `_finalize_plan(plan, request, compiled_locally) -> ExecutionPlan`
Validates, adds metadata, infers mode from tool permissions.

## LocalCompiler

```python
compiler = LocalCompiler(available_tools)

plan = compiler.compile("deduplicate then sort then count")
# Returns ExecutionPlan with 3 sequential steps
```

### Pattern Matching
```python
PATTERNS = [
    (r"\b(dedup|unique|remove duplicates)\b", "deduplicate", ...),
    (r"\b(sort|alphabetize)\b", "sort", ...),
    (r"\b(count|stats)\b", "count", ...),
    (r"\b(keywords|frequen|top words)\b", "keywords", ...),
    (r"\b(snapshot|a11y)\b", "snapshot", ...),
    # ...
]
```

### Mode Inference
```python
def _infer_mode(self, permissions: set) -> ExecutionMode:
    if permissions == {ToolPermission.COMPUTE}:
        return ExecutionMode.ULTRA_FAST
    if ToolPermission.BROWSER in permissions or ToolPermission.DESKTOP in permissions:
        return ExecutionMode.COMPUTER_USE
    if ToolPermission.NETWORK in permissions:
        return ExecutionMode.BALANCED
    return ExecutionMode.BALANCED
```

## PlannerConfig

```python
@dataclass
class PlannerConfig:
    enable_llm_fallback: bool = True
    llm_timeout_seconds: int = 25
    max_plan_steps: int = 12
    require_approval_for_network: bool = True
```

## Factory Functions

```python
from packages.planner import LocalCompiler, StructuredPlanner, create_compiler

# Local compiler only
compiler = create_compiler(tools)

# Full planner with LLM fallback
planner = StructuredPlanner(
    available_tools=tools,
    model_router=model_router,
    config=PlannerConfig()
)
```

## Usage Examples

### Basic Planning
```python
tools = {
    "count": ToolSpec(name="count", description="Count words", 
                      permission=ToolPermission.COMPUTE, ...),
    "sort": ToolSpec(name="sort", description="Sort lines", 
                     permission=ToolPermission.COMPUTE, ...),
}

compiler = create_compiler(tools)
plan = compiler.compile("deduplicate then sort and count")
```

### With LLM Fallback
```python
from packages.model_router import create_router_from_env

router = create_router_from_env()
await router.initialize()

planner = StructuredPlanner(tools=tools, model_router=router)

plan = await planner.plan(PlannerRequest(
    objective="Research AI companies and export CSV",
    source="",
    available_tools=manifests,
    mode="research"
))
```

## Error Handling

```python
try:
    plan = await planner.plan(request)
except ValueError as e:
    # Invalid objective or tool configuration
    handle_error(e)
except Exception as e:
    # LLM failure, network error, etc.
    handle_error(e)
```

## Testing

```python
# tests/test_planner.py
def test_local_compiler():
    compiler = LocalCompiler(tools)
    plan = compiler.compile("deduplicate then sort")
    assert len(plan.steps) == 2
    assert plan.steps[0].tool == "deduplicate"
    assert plan.steps[1].depends_on == ["step_0"]

@pytest.mark.asyncio
async def test_structured_planner():
    planner = StructuredPlanner(tools, model_router=None)
    request = PlannerRequest(
        objective="deduplicate then sort",
        available_tools=manifests,
        mode="balanced"
    )
    plan = await planner.plan(request)
    assert plan.context["compiled_locally"] == True
```