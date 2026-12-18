# Recovery Architecture

VYOM's recovery system provides automatic failure detection, retry strategies, checkpoint restoration, and replanning capabilities.

## Recovery Strategies

```
┌─────────────────────────────────────────────────────────────────┐
│                    RecoveryAgent                                 │
├─────────────────────────────────────────────────────────────────┤
│  1. RETRY                  │  4. CHECKPOINT_RESTORE              │
│     Exponential backoff    │     Restore from last checkpoint    │
├────────────────────────────┼────────────────────────────────────┤
│  2. ALT_SELECTOR           │  5. SKIP_STEP                       │
│     Try alternative        │     Skip non-critical step          │
│     selectors              │                                     │
├────────────────────────────┼────────────────────────────────────┤
│  3. ALT_STRATEGY           │  6. REPLAN                          │
│     Switch browser strategy│     Regenerate execution plan       │
└────────────────────────────┴────────────────────────────────────┘
```

## Recovery Strategies

### 1. Retry Strategy
```python
async def _retry_strategy(self, step, plan, error, context):
    delay = min(
        self.retry_base_delay * (2 ** step.retry_count),
        self.max_retry_delay
    )
    await asyncio.sleep(delay)
    step.retry_count += 1
    
    return RecoveryResult(
        success=True,
        strategy_used=RecoveryStrategy.RETRY,
        message=f"Retry {step.retry_count}/{self.max_retries} after {delay:.1f}s"
    )
```

### 2. Alternative Selector Strategy
```python
async def _alternative_selector_strategy(self, step, plan, error, context):
    if not self.browser_engine or not hasattr(self.browser_engine, 'heal_selector'):
        return RecoveryResult(success=False, ...)

    current_selector = step.input.get("selector") or step.selector
    if not current_selector:
        return RecoveryResult(success=False, ...)

    healed = await self.browser_engine.heal_selector(None, current_selector)
    
    if healed and healed != current_selector:
        new_step = ExecutionStep(
            id=step.id,
            tool=step.tool,
            description=step.description,
            input={**step.input, "selector": healed},
            depends_on=step.depends_on,
            status=StepStatus.PENDING,
            retry_count=0,
        )
        return RecoveryResult(success=True, new_step=new_step, ...)

    # Try cached alternatives
    alternatives = self._selector_alternatives.get(current_selector, [])
    for alt in alternatives:
        new_step = ExecutionStep(
            id=step.id,
            tool=step.tool,
            description=step.description,
            input={**step.input, "selector": alt},
            depends_on=step.depends_on,
            status=StepStatus.PENDING,
            retry_count=0,
        )
        return RecoveryResult(success=True, new_step=new_step, ...)

    return RecoveryResult(success=False, ...)
```

### 3. Alternative Strategy Strategy
```python
async def _alternative_strategy_strategy(self, step, plan, error, context):
    if not self.browser_engine:
        return RecoveryResult(success=False, message="No browser engine")

    return RecoveryResult(
        success=True,
        strategy_used=RecoveryStrategy.ALTERNATIVE_STRATEGY,
        message="Switching to next browser strategy"
    )
```

### 4. Checkpoint Restore Strategy
```python
async def _checkpoint_restore_strategy(self, step, plan, error, context):
    checkpoint_mgr = context.get("checkpoint_manager")
    if not checkpoint_mgr:
        return RecoveryResult(success=False, message="No checkpoint manager")

    restored = await checkpoint_mgr.restore(plan.id)
    if restored:
        return RecoveryResult(
            success=True,
            strategy_used=RecoveryStrategy.CHECKPOINT_RESTORE,
            message="Restored from checkpoint",
            modified_plan=restored
        )

    return RecoveryResult(success=False, message="No valid checkpoint")
```

### 5. Skip Step Strategy
```python
async def _skip_step_strategy(self, step, plan, error, context):
    has_dependents = any(step.id in s.depends_on for s in plan.steps)

    if has_dependents:
        return RecoveryResult(
            success=False,
            strategy_used=RecoveryStrategy.SKIP_STEP,
            message="Step has dependents, cannot skip"
        )

    step.status = StepStatus.SKIPPED
    return RecoveryResult(
        success=True,
        strategy_used=RecoveryStrategy.SKIP_STEP,
        message=f"Skipped non-critical step {step.id}"
    )
```

### 6. Replan Strategy
```python
async def _replan_strategy(self, step, plan, error, context):
    if not self.planner:
        return RecoveryResult(
            success=False,
            strategy_used=RecoveryStrategy.REPLAN,
            message="No planner available for replanning"
        )

    return RecoveryResult(
        success=True,
        strategy_used=RecoveryStrategy.REPLAN,
        message="Replanning required"
    )
```

## Strategy Selection

```python
def _select_strategies(self, step, error, context) -> List[RecoveryStrategy]:
    strategies = []
    error_msg = str(error).lower()
    error_type = type(error).__name__

    # Always try retry first (unless max retries exceeded)
    if step.retry_count < self.max_retries:
        strategies.append(RecoveryStrategy.RETRY)

    # Network/timeout errors -> alternative strategy
    if any(e in error_msg for e in ["timeout", "connection", "network", "unreachable"]):
        if step.permission in (ToolPermission.BROWSER, ToolPermission.NETWORK):
            strategies.append(RecoveryStrategy.ALTERNATIVE_STRATEGY)

    # Selector/element errors -> alternative selector
    if any(e in error_msg for e in ["not found", "selector", "element", "no such element"]):
        if step.permission == ToolPermission.BROWSER:
            strategies.append(RecoveryStrategy.ALTERNATIVE_SELECTOR)

    # Verification failed -> try alternative approach
    if "verification" in error_msg or "verify" in error_msg:
        strategies.append(RecoveryStrategy.ALTERNATIVE_STRATEGY)

    # Checkpoint restore for any recoverable error
    if context.get("has_checkpoint", False):
        strategies.append(RecoveryStrategy.CHECKPOINT_RESTORE)

    # Skip for non-critical steps
    if not step.depends_on and step.permission == ToolPermission.COMPUTE:
        strategies.append(RecoveryStrategy.SKIP_STEP)

    # Replan as last resort (if planner available)
    if self.planner:
        strategies.append(RecoveryStrategy.REPLAN)

    return strategies
```

## Recovery Result

```python
@dataclass
class RecoveryResult:
    success: bool
    strategy_used: RecoveryStrategy
    message: str
    new_step: Optional[ExecutionStep] = None
    modified_plan: Optional[ExecutionPlan] = None
```

## Recovery Agent

```python
class RecoveryAgent:
    def __init__(self, browser_engine=None, verifier=None, planner=None, **kwargs):
        self.browser_engine = browser_engine
        self.verifier = verifier
        self.planner = planner
        self.max_retries = kwargs.get("max_retries", 3)
        self.retry_base_delay = kwargs.get("retry_base_delay", 0.5)
        self.max_retry_delay = kwargs.get("max_retry_delay", 30.0)

        self._recovery_history = defaultdict(list)
        self._selector_alternatives = defaultdict(list)
        self._strategies = {
            RecoveryStrategy.RETRY: self._retry_strategy,
            RecoveryStrategy.ALTERNATIVE_SELECTOR: self._alternative_selector_strategy,
            RecoveryStrategy.ALTERNATIVE_STRATEGY: self._alternative_strategy_strategy,
            RecoveryStrategy.CHECKPOINT_RESTORE: self._checkpoint_restore_strategy,
            RecoveryStrategy.SKIP_STEP: self._skip_step_strategy,
            RecoveryStrategy.REPLAN: self._replan_strategy,
        }

    async def recover(self, step, plan, error, context):
        strategies = self._select_strategies(step, error, context)

        for strategy in strategies:
            handler = self._strategies.get(strategy)
            if not handler:
                continue

            try:
                result = await handler(step, plan, error, context)
                if result.success:
                    self._record_recovery(plan.id, step.id, strategy, True)
                    return result
                else:
                    self._record_recovery(plan.id, step.id, strategy, False)
            except Exception as e:
                self._record_recovery(plan.id, step.id, strategy, False, str(e))

        return RecoveryResult(
            success=False,
            strategy_used=RecoveryStrategy.MANUAL_INTERVENTION,
            message="All recovery strategies exhausted. Manual intervention required."
        )

    def _record_recovery(self, plan_id, step_id, strategy, success, error=None):
        self._recovery_history[plan_id].append({
            "step_id": step_id,
            "strategy": strategy.value,
            "success": success,
            "error": error,
            "timestamp": time.time(),
        })

    def _record_failure(self, plan_id, step_id, error):
        self._recovery_history[plan_id].append({
            "step_id": step_id,
            "error": str(error),
            "error_type": type(error).__name__,
            "timestamp": time.time(),
            "type": "failure",
        })

    def _record_recovery(self, plan_id, step_id, strategy, success, error=None):
        self._recovery_history[plan_id].append({
            "step_id": step_id,
            "strategy": strategy.value,
            "success": success,
            "error": error,
            "timestamp": time.time(),
            "type": "recovery",
        })

    def get_recovery_stats(self, plan_id):
        history = self._recovery_history.get(plan_id, [])
        failures = [h for h in history if h["type"] == "failure"]
        recoveries = [h for h in history if h["type"] == "recovery"]
        successful = [r for r in recoveries if r["success"]]

        return {
            "total_failures": len(failures),
            "total_recoveries": len(recoveries),
            "successful_recoveries": len(successful),
            "recovery_rate": len(successful) / len(recoveries) if recoveries else 0,
            "strategies_used": list(set(r["strategy"] for r in recoveries)),
        }

    def add_selector_alternative(self, original: str, alternative: str):
        self._selector_alternatives[original].append(alternative)
```

## Checkpoint Manager

```python
@dataclass
class Checkpoint:
    plan_id: str
    step_index: int
    plan_state: Dict[str, Any]
    step_outputs: Dict[str, Any]
    timestamp: float = field(default_factory=time.time)
    checksum: str = ""

    def __post_init__(self):
        if not self.checksum:
            self.checksum = self._compute_checksum()

    def _compute_checksum(self) -> str:
        content = f"{self.plan_id}{self.step_index}{json.dumps(self.plan_state, sort_keys=True)}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def verify(self) -> bool:
        return self.checksum == self._compute_checksum()


class CheckpointManager:
    def __init__(
        self,
        storage_dir: str = "./checkpoints",
        max_checkpoints_per_plan: int = 10,
        checkpoint_interval: int = 3,
        enable_auto_checkpoint: bool = True,
    ):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.max_checkpoints_per_plan = max_checkpoints_per_plan
        self.checkpoint_interval = checkpoint_interval
        self.enable_auto_checkpoint = enable_auto_checkpoint
        self._checkpoints: Dict[str, List[Checkpoint]] = {}
        self._lock = asyncio.Lock()

    async def save_checkpoint(
        self,
        plan: ExecutionPlan,
        completed_step_index: int,
        step_outputs: Dict[str, Any],
    ) -> Optional[Checkpoint]:
        if not self.enable_auto_checkpoint:
            return None

        if completed_step_index % self.checkpoint_interval != 0:
            return None

        async with self._lock:
            plan_state = {
                "id": plan.id,
                "objective": plan.objective,
                "steps": [
                    {
                        "id": s.id,
                        "tool": s.tool,
                        "description": s.description,
                        "input": s.input,
                        "depends_on": s.depends_on,
                        "status": s.status.value,
                        "retry_count": s.retry_count,
                        "max_retries": s.max_retries,
                        "timeout_seconds": s.timeout_seconds,
                        "requires_approval": s.requires_approval,
                        "parallel_group": s.parallel_group,
                    }
                    for s in plan.steps
                ],
                "state": plan.state.value,
                "mode": plan.mode.value,
                "priority": plan.priority,
                "metadata": plan.metadata,
                "context": plan.context,
            }

            checkpoint = Checkpoint(
                plan_id=plan.id,
                step_index=completed_step_index,
                plan_state=plan_state,
                step_outputs=step_outputs,
            )

            if plan.id not in self._checkpoints:
                self._checkpoints[plan.id] = []
            self._checkpoints[plan.id].append(checkpoint)

            if len(self._checkpoints[plan.id]) > self.max_checkpoints_per_plan:
                self._checkpoints[plan.id] = self._checkpoints[plan.id][-self.max_checkpoints_per_plan:]

            await self._persist_checkpoint(checkpoint)
            return checkpoint

    async def _persist_checkpoint(self, checkpoint: Checkpoint):
        filename = self.storage_dir / f"{checkpoint.plan_id}_{checkpoint.step_index}_{checkpoint.timestamp}.cp"
        try:
            data = {
                "plan_id": checkpoint.plan_id,
                "step_index": checkpoint.step_index,
                "plan_state": checkpoint.plan_state,
                "step_outputs": checkpoint.step_outputs,
                "timestamp": checkpoint.timestamp,
                "checksum": checkpoint.checksum,
            }
            with open(filename, "w") as f:
                json.dump(data, f)
        except Exception:
            pass

    async def restore(self, plan_id: str) -> Optional[ExecutionPlan]:
        async with self._lock:
            checkpoints = self._checkpoints.get(plan_id, [])
            disk_checkpoints = await self._load_checkpoints_from_disk(plan_id)
            checkpoints.extend(disk_checkpoints)

            if not checkpoints:
                return None

            for cp in sorted(checkpoints, key=lambda c: c.timestamp, reverse=True):
                if cp.verify() and cp.plan_id == plan_id:
                    try:
                        return self._deserialize_plan(cp.plan_state)
                    except Exception:
                        continue
            return None

    def _deserialize_plan(self, plan_state: Dict) -> ExecutionPlan:
        from packages.shared.types import ExecutionPlan, ExecutionStep, StepStatus, ExecutionMode, AgentState

        steps = [
            ExecutionStep(
                id=s["id"],
                tool=s["tool"],
                description=s["description"],
                input=s["input"],
                depends_on=s["depends_on"],
                status=StepStatus(s["status"]),
                retry_count=s.get("retry_count", 0),
                max_retries=s.get("max_retries", 2),
                timeout_seconds=s.get("timeout_seconds", 30),
                requires_approval=s.get("requires_approval", False),
                parallel_group=s.get("parallel_group"),
            )
            for s in plan_state["steps"]
        ]

        plan = ExecutionPlan(
            id=plan_state["id"],
            objective=plan_state["objective"],
            steps=steps,
            state=AgentState(plan_state["state"]),
            mode=ExecutionMode(plan_state["mode"]),
            priority=plan_state.get("priority", 0),
            metadata=plan_state.get("metadata", {}),
            context=plan_state.get("context", {}),
        )
        return plan
```

## Integration with Executor

```python
class RecoveryExecutor:
    def __init__(self, agent_core, recovery_agent, checkpoint_manager):
        self.agent_core = agent_core
        self.recovery_agent = recovery_agent
        self.checkpoint_manager = checkpoint_manager

    async def execute_with_recovery(self, plan: ExecutionPlan, tool_executor, verifier, progress_callback):
        plan_id = plan.id
        step_outputs = {}

        while plan.has_pending_steps():
            groups = plan.get_parallel_groups()

            for group_name, steps in groups.items():
                if len(steps) == 1:
                    await self._execute_with_recovery(steps[0], plan, tool_executor, verifier)
                else:
                    await asyncio.gather(*[
                        self._execute_with_recovery(s, plan, tool_executor, verifier)
                        for s in steps
                    ])

                # Save checkpoint after each group
                step_outputs.update({s.id: s.result.output for s in steps if s.result})
                await self.checkpoint_manager.save_checkpoint(plan, len(step_outputs), step_outputs)

                if progress_callback:
                    await progress_callback(plan)

            # Check for failed steps needing recovery
            if self.recovery_agent and plan.has_failed_steps():
                await self.recovery_agent.recover(plan, tool_executor, verifier)

        return plan

    async def _execute_with_recovery(self, step, plan, tool_executor, verifier):
        for attempt in range(step.max_retries + 1):
            try:
                async with self._execution_semaphore:
                    result = await tool_executor(step, plan)

                step.result = result

                if result.status == StepStatus.COMPLETED:
                    return

            except Exception as e:
                if attempt < step.max_retries:
                    await asyncio.sleep(0.5 * (2 ** attempt))
                    continue

                # Try recovery
                recovery_result = await self.recovery_agent.recover(step, plan, e, {
                    "has_checkpoint": True,
                    "checkpoint_manager": self.checkpoint_manager,
                })

                if recovery_result.success and recovery_result.new_step:
                    step = recovery_result.new_step
                    continue

                raise
```

## Configuration

```python
@dataclass
class RecoveryConfig:
    max_retries: int = 3
    retry_base_delay: float = 0.5
    max_retry_delay: float = 30.0
    enable_selector_healing: bool = True
    enable_checkpointing: bool = True
    checkpoint_interval: int = 3
    max_checkpoints_per_plan: int = 10
    enable_replanning: bool = True
```

## Best Practices

1. **Always checkpoint** - Save state after each parallel group
2. **Log recovery attempts** - Track what strategies work
3. **Test failure scenarios** - Simulate failures in tests
4. **Monitor recovery rates** - Alert if recovery rate drops
5. **Set appropriate timeouts** - Prevent infinite retries
6. **Limit concurrent recoveries** - Prevent resource exhaustion