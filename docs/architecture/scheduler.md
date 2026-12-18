# Scheduler Architecture

VYOM's scheduler provides cron-based scheduling, event-driven triggers, and durable workflow execution.

## Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        Scheduler                                  │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │   Cron       │  │   Event Bus  │  │  Webhook     │          │
│  │  Schedules   │  │  Triggers    │  │  Triggers    │          │
│  └──────┬───────┘ └──────┬───────┘ └──────┬───────┘          │
│         │                │                │                    │
│         └────────────────┼────────────────┘                    │
│                          ▼                                     │
│              ┌─────────────────────────┐                       │
│              │      Workflow Runner    │                       │
│              │  (Parallel + Semaphore) │                       │
│              └───────────┬─────────────┘                       │
│                          ▼                                     │
│         ┌─────────────────────────────────┐                   │
│         │     Checkpoint Manager          │                   │
│         │  (Persistent + Disk)            │                   │
└─────────────────────────────────────────────────────────────────┘
```

## Trigger Types

### 1. Schedule Trigger (Cron)
```python
schedule = Schedule(
    cron_expression="0 6 * * *",  # Daily at 6 AM
    timezone="UTC",
    config={
        "workflow_id": "daily-report",
        "input_data": {"date": "{{now}}"},
    }
)
```

Features:
- Standard cron expressions (5-field)
- Timezone support
- Max runs limit
- Next run calculation via `croniter`

### 2. Webhook Trigger
```python
webhook = WebhookTrigger(
    path="/webhook/github",
    secret="secret-for-signature",
    allowed_ips=["192.30.252.0/22"],
    required_headers={"X-GitHub-Event": "push"},
)
```

Features:
- HMAC signature verification
- IP allowlisting
- Header validation
- Payload parsing

### 3. Event Trigger
```python
event = EventTrigger(
    event_name="task.completed",
    filter_expression="$.workflow_id == 'daily-report'",
    debounce_ms=1000,
)
```

Features:
- Wildcard pattern matching (`task.*`)
- JSONPath filtering
- Debouncing
- Priority handling

### 4. Manual Trigger
```python
manual = Trigger(type=TriggerType.MANUAL)
```

## Scheduler Loop

```python
async def _scheduler_loop(self):
    while self._running:
        await self._check_schedules()
        await asyncio.sleep(1)

async def _check_schedules(self):
    now = time.time()
    for trigger in self._triggers.values():
        if not trigger.enabled or trigger.type != TriggerType.SCHEDULE:
            continue
        if trigger.next_run and trigger.next_run <= now:
            await self.trigger_workflow(...)
            trigger.last_run = now
            trigger.run_count += 1
            trigger.next_run = self._calculate_next_run(trigger)
```

## Workflow Execution

```python
async def _execute_workflow(self, run: WorkflowRun):
    async with self._semaphore:  # Max concurrent limit
        run.status = RUNNING
        task = asyncio.create_task(self._run_with_timeout(run))
        self._running[run.id] = task
        
        try:
            await task
        finally:
            self._running.pop(run.id)
            run.completed_at = time.time()
            run.duration_ms = (run.completed_at - run.started_at) * 1000

async def _run_with_timeout(self, run):
    workflow = self._workflows[run.workflow_id]
    result = await asyncio.wait_for(
        self.workflow_executor(workflow, run.input_data),
        timeout=self.default_timeout
    )
    run.output_data = result
    run.status = COMPLETED
```

## Concurrency Control

```python
self._semaphore = asyncio.Semaphore(max_concurrent=5)

async def _execute_step(self, step, plan, ...):
    async with self._semaphore:
        # Execute with semaphore limiting concurrency
```

### Parallel Groups
```python
# Steps with same parallel_group run concurrently
groups = plan.get_parallel_groups()
for group_name, steps in groups.items():
    if len(steps) == 1:
        await execute(steps[0])
    else:
        await asyncio.gather(*[execute(s) for s in steps])
```

## Event Bus Integration

```python
class EventBus:
    def subscribe(self, pattern, handler, filter="", priority=0, once=False):
        # pattern supports wildcards: "task.*", "workflow.*"
    
    async def emit(self, event) -> List[Any]:
        # Exact matches + wildcard matches
        # Filter via JSONPath
        # Priority ordering
        # Once subscriptions auto-unsubscribe
```

### Event Names
```python
class EventNames:
    TASK_CREATED = "task.created"
    TASK_STARTED = "task.started"
    TASK_COMPLETED = "task.completed"
    TASK_FAILED = "task.failed"
    STEP_STARTED = "step.started"
    STEP_COMPLETED = "step.completed"
    WORKFLOW_STARTED = "workflow.started"
    # ... more
```

### Subscribe Decorator
```python
@event_handler("task.completed", priority=10)
async def on_task_completed(event: Event):
    # High priority handler
    pass

@on_event("workflow.failed")
async def on_workflow_failed(event: Event):
    pass
```

## Persistence

### SQLite Schema
```sql
CREATE TABLE triggers (
    id TEXT PRIMARY KEY,
    type TEXT, name TEXT, enabled INTEGER,
    config TEXT, created_at REAL, updated_at REAL
);

CREATE TABLE runs (
    id TEXT PRIMARY KEY,
    workflow_id TEXT, trigger_id TEXT,
    trigger_type TEXT, status TEXT,
    input_data TEXT, output_data TEXT,
    error TEXT, started_at REAL, completed_at REAL,
    duration_ms REAL, plan_id TEXT, retry_count INTEGER
);
```

### Checkpoint Manager
```python
class CheckpointManager:
    async def save_checkpoint(plan, step_index, step_outputs):
        # Serialize plan state + step outputs
        # Persist to disk with checksum
    
    async def restore(plan_id) -> Optional[ExecutionPlan]:
        # Load latest valid checkpoint
        # Verify checksum
        # Return deserialized plan
```

### Automatic Checkpointing
```python
# Every N completed steps
if completed_step_index % checkpoint_interval == 0:
    await checkpoint_mgr.save_checkpoint(plan, step_index, outputs)
```

## Webhook Server

```python
# Built into API
@app.post("/api/webhooks/{trigger_id}")
async def webhook_trigger(trigger_id: str, request: Request):
    # Verify signature
    # Parse payload
    # Emit event
    # Return 200/400
```

### Security
- HMAC signature verification (`X-Hub-Signature-256`)
- IP allowlisting
- Required header validation
- Rate limiting

## Monitoring

### Metrics
```python
stats = scheduler.get_stats()
# {
#   "total_triggers": 10,
#   "enabled_triggers": 8,
#   "total_workflows": 5,
#   "total_runs": 1234,
#   "running": 2,
#   "completed": 1100,
#   "failed": 50,
#   "running_workflows": ["run_abc", "run_def"]
# }
```

### Run History
```python
runs = scheduler.list_runs(
    workflow_id="daily-report",
    status=WorkflowStatus.COMPLETED,
    limit=100
)
```

## Configuration

```python
scheduler = Scheduler(
    workflow_executor=my_executor,
    max_concurrent=5,
    default_timeout=3600,
    db_path="/data/scheduler.db",
)
```

## Best Practices

1. **Idempotent workflows** - Safe to retry
2. **Explicit timeouts** - Prevent hanging
3. **Idempotent webhooks** - Handle duplicates
4. **Monitor run duration** - Alert on anomalies
4. **Graceful shutdown** - Wait for running workflows