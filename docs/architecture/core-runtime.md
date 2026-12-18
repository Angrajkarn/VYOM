# Core Runtime Architecture

The VYOM core runtime is the orchestration layer that coordinates all agent activities.

## AgentCore

The `AgentCore` class is the central orchestration component.

### Responsibilities
- Plan creation and management
- Tool execution orchestration
- Parallel step execution with semaphore
- Verification integration
- Recovery coordination
- Progress callbacks via WebSocket

### Key Components

```python
class AgentCore:
    def __init__(self, tools, config, model_router):
        self.tools = tools
        self.config = config
        self.model_router = model_router
        self.planner = StructuredPlanner(tools, model_router)
        self._running_plans = {}
        self._execution_semaphore = asyncio.Semaphore(max_concurrent)
```

### Plan Creation
```python
async def create_plan(self, objective, source, mode, context):
    request = PlannerRequest(
        objective=objective,
        source=source,
        available_tools=self.tool_manifests,
        mode=mode,
        context=context,
    )
    return await self.planner.plan(request)
```

### Plan Execution
```python
async def execute_plan(self, plan, tool_executor, verifier, recovery, progress_callback):
    while plan.has_pending_steps():
        groups = plan.get_parallel_groups()
        for group_name, steps in groups.items():
            if len(steps) == 1:
                await self._execute_step(steps[0], ...)
            else:
                await asyncio.gather(*[
                    self._execute_step(s, ...) for s in steps
                ])
            await progress_callback(plan)
```

## Planner

The `StructuredPlanner` combines local compilation with LLM fallback.

### Local Compiler (`LocalCompiler`)
Fast deterministic planning via keyword matching:

```python
PATTERNS = [
    (r"\b(dedup|unique|remove duplicates)\b", "deduplicate", ...),
    (r"\b(sort|alphabetize)\b", "sort", ...),
    (r"\b(research|search)\b", "research", ...),
    # ... more patterns
]
```

- Splits objective by "then" or "→" for sequential stages
- Groups parallel operations within same stage
- Returns `ExecutionPlan` or `None` (needs LLM)

### LLM Planner (`StructuredPlanner`)
Structured output with validation:

```python
PROMPT = """Return ONLY JSON {"steps":[{"tool":"count","needs":[]}]}
Choose only {available_tools}. needs lists earlier indices.
Empty needs reads source. If impossible return {}."""
```

- Uses structured output (Pydantic schema)
- Validates against available tools
- Adds approval gates for network/file/desktop tools

### Modes
| Mode | Behavior |
|-------|----------|
| `ultra_fast` | Local only, no LLM |
| `balanced` | Local first, LLM fallback |
| `deep_reasoning` | LLM for complex planning |
| `research` | Multi-source research |
| `computer_use` | Browser/desktop focus |
| `fully_local` | Local models only |
| `cost_optimized` | Minimize API calls |

## Model Router

Dynamic model selection across providers:

```python
router = ModelRouter(providers)

decision = await router.route(
    task_type="planning",
    required_caps=[ModelCapability.TOOL_CALLING, ModelCapability.STRUCTURED_OUTPUT],
    mode=ExecutionMode.BALANCED,
    context={"objective": objective}
)

response = await router.call(routing, request)
```

### Provider Support
| Provider | Type | Models |
|----------|------|--------|
| OpenAI | OpenAI-compatible | gpt-4o, gpt-4o-mini |
| Anthropic | Anthropic | claude-3.5-sonnet |
| Ollama | Local | llama3.1, mistral |
| Gemini | Google | gemini-1.5-flash/pro |
| Together/Groq/OpenRouter | OpenAI-compat | various |

### Routing Logic
- Filters by required capabilities
- Scores by latency, cost, success rate, capability match
- Mode-specific weights (ultra_fast → latency, cost_optimized → cost)

## Execution Engine

### Parallel Execution
- Semaphore limits concurrent steps (`max_concurrent=4`)
- Steps in same `parallel_group` run concurrently
- Dependencies via `depends_on` (step IDs)

### Step Execution
```python
async def _execute_step(step, plan, tool_executor, verifier, recovery, callback):
    for attempt in range(max_retries + 1):
        try:
            result = await tool_executor(step, plan)
            
            # Verification
            if verifier and result.status == COMPLETED:
                verified = await verifier.verify(step, result, plan)
                if not verified.passed:
                    raise VerificationFailed(verified.issues)
            
            step.status = COMPLETED
            step.result = result
            break
        except Exception as e:
            if attempt < max_retries:
                await asyncio.sleep(0.5 * 2**attempt)  # Exponential backoff
            else:
                step.status = FAILED
                step.error = str(e)
```

### Checkpointing
- After each parallel group completes
- Stores step outputs, plan state
- Enables crash recovery

## Verification Agent

### Dual-Layer Verification

#### Layer 1: Deterministic
```python
VERIFIERS = {
    "count": verify_count,
    "deduplicate": verify_deduplicate,
    "sort": verify_sort,
    "keywords": verify_keywords,
    # ...
}
```
- 100% reliable for compute tools
- Exact output validation

#### Layer 2: LLM Judge
```python
async def verify(self, step, result, context):
    prompt = f"""OBJECTIVE: {objective}
    STEP: {step_desc}
    INPUT: {input}
    OUTPUT: {output}
    
    Return {{"passed": true/false, "confidence": 0.0-1.0, "issues": []}}"""
    
    response = await router.call_structured(...)
    return VerificationResult(...)
```

- For browser, network, desktop tools
- Semantic correctness validation
- Confidence scoring

## Recovery Agent

### Strategies
| Strategy | Trigger |
|----------|---------|
| `RETRY` | Transient errors, timeouts |
| `ALT_SELECTOR` | Element not found |
| `ALT_STRATEGY` | Strategy failure (switch browser method) |
| `CHECKPOINT_RESTORE` | Crash recovery |
| `SKIP_STEP` | Non-critical step failure |
| `REPLAN` | Complex failure, planner available |

### Checkpoint Manager
```python
checkpoint = Checkpoint(
    plan_id=plan.id,
    step_index=completed_step,
    plan_state=serialized_plan,
    step_outputs=outputs,
    timestamp=time.time(),
)
```

## State Management

### SQLite WAL
- `tasks` table: id, goal, source, graph, state, outputs, events
- `events` table: seq, task_id, timestamp, message
- `flows` table: saved workflows
- `vectors` table: embeddings for semantic search
- `metrics` table: counters for monitoring

### State Transitions
```
PENDING → QUEUED → RUNNING → COMPLETED
                ↓
           REQUIRES_APPROVAL → QUEUED
                ↓
              FAILED → (recovery) → QUEUED
```

## Configuration

```python
config = AgentConfig(
    enable_llm_planning=True,
    default_mode=ExecutionMode.BALANCED,
    max_concurrent_steps=4,
    step_timeout_seconds=30,
    enable_verification=True,
    enable_recovery=True,
    security_policy=SecurityPolicy(...),
)
```

## Monitoring

### Metrics (Prometheus)
```
vyom_created_total
vyom_completed_total
vyom_failed_total
vyom_verified_steps_total
vyom_tool_seconds_total
vyom_reported_tokens_total
vyom_tasks{state="running"} 5
vyom_stopped 0
```

### Health Endpoints
```
GET /health     → {"alive": true}
GET /ready      → {"ready": true}  # DB + workers
GET /metrics    → Prometheus format
```