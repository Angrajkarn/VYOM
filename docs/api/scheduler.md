# Scheduler API Reference

Complete reference for VYOM's scheduling and event-driven workflow system.

## Scheduler

Main scheduler for managing workflow triggers and executions.

```python
from packages.scheduler import create_scheduler, Scheduler, Schedule, Trigger
from packages.shared.types import ExecutionMode, TriggerType, WorkflowStatus

scheduler = create_scheduler(
    workflow_executor=my_executor,
    max_concurrent=5,
    default_timeout=3600,
    db_path="./scheduler.db"
)
await scheduler.initialize()
```

## Core Classes

### Scheduler

```python
class Scheduler:
    def __init__(
        self,
        workflow_executor: Optional[Callable] = None,
        max_concurrent: int = 5,
        default_timeout: int = 3600,
        db_path: Optional[str] = None,
    ):
        ...
    
    async def initialize(self, db_path: Optional[str] = None):
        """Initialize scheduler with optional persistence."""
    
    async def shutdown(self):
        """Graceful shutdown with pending workflow completion."""
    
    def register_workflow(self, workflow_id: str, plan: ExecutionPlan):
        """Register a workflow for execution."""
    
    def add_trigger(self, trigger: Trigger) -> str:
        """Add a trigger to the scheduler. Returns trigger ID."""
    
    def remove_trigger(self, trigger_id: str) -> bool:
        """Remove a trigger."""
    
    def enable_trigger(self, trigger_id: str, enabled: bool = True) -> bool:
        """Enable or disable a trigger."""
    
    async def trigger_workflow(
        self,
        workflow_id: str,
        trigger_id: str,
        input_data: Optional[Dict[str, Any]] = None,
    ) -> WorkflowRun:
        """Manually trigger a workflow execution."""
    
    def get_trigger(self, trigger_id: str) -> Optional[Trigger]:
        """Get trigger by ID."""
    
    def list_triggers(self) -> List[Trigger]:
        """List all triggers."""
    
    def get_run(self, run_id: str) -> Optional[WorkflowRun]:
        """Get workflow run by ID."""
    
    def list_runs(
        self,
        workflow_id: Optional[str] = None,
        status: Optional[WorkflowStatus] = None,
        limit: int = 100,
    ) -> List[WorkflowRun]:
        """List workflow runs with optional filters."""
    
    def get_stats(self) -> Dict[str, Any]:
        """Get scheduler statistics."""
```

### Trigger Types

#### Schedule Trigger (Cron)
```python
schedule = Schedule(
    cron_expression="0 6 * * *",  # Daily at 6 AM UTC
    timezone="UTC",
    config={
        "workflow_id": "daily-report",
        "input_data": {"date": "{{now}}"},
    }
)
```

#### Event Trigger
```python
event_trigger = EventTrigger(
    event_name="task.completed",
    filter_expression="$.workflow_id == 'daily-report'",
    debounce_ms=1000,
)
```

#### Webhook Trigger
```python
webhook = WebhookTrigger(
    path="/webhook/github",
    secret="webhook-secret",
    allowed_ips=["192.30.252.0/22"],
    required_headers={"X-GitHub-Event": "push"},
)
```

### Trigger Base Class

```python
class Trigger:
    id: str
    type: TriggerType
    name: str
    enabled: bool
    config: Dict[str, Any]
    created_at: float
    updated_at: float
```

### TriggerType Enum
```python
class TriggerType(Enum):
    SCHEDULE = "schedule"
    WEBHOOK = "webhook"
    EVENT = "event"
    MANUAL = "manual"
    FILE_WATCH = "file_watch"
    API_POLL = "api_poll"
```

### Schedule (extends Trigger)
```python
class Schedule(Trigger):
    type: TriggerType = TriggerType.SCHEDULE
    cron_expression: str = ""
    timezone: str = "UTC"
    next_run: Optional[float] = None
    last_run: Optional[float] = None
    run_count: int = 0
    max_runs: Optional[int] = None
```

### EventTrigger (extends Trigger)
```python
class EventTrigger(Trigger):
    type: TriggerType = TriggerType.EVENT
    event_name: str = ""
    filter_expression: str = ""
    debounce_ms: int = 0
```

### WebhookTrigger (extends Trigger)
```python
class WebhookTrigger(Trigger):
    type: TriggerType = TriggerType.WEBHOOK
    path: str = ""
    secret: Optional[str] = None
    allowed_ips: List[str] = field(default_factory=list)
    required_headers: Dict[str, str] = field(default_factory=dict)
```

## WorkflowRun

```python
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

## Workflow Execution

```python
# Manual trigger
run = await scheduler.trigger_workflow(
    workflow_id="daily-report",
    trigger_id="manual-trigger",
    input_data={"date": "2024-01-15"}
)

# Get run status
run = scheduler.get_run(run_id)
print(run.status, run.output_data)
```

## Scheduler Loop

The scheduler runs a continuous loop checking for due schedules:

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

## Event Bus Integration

```python
scheduler.set_event_bus(event_bus)

# Event triggers automatically fire when events match
event_bus.emit(Event(name="task.completed", payload={"workflow_id": "daily-report"}))
```

## Webhook Server

Built into the API server:

```python
# POST /api/webhooks/{trigger_id}
# Body: webhook payload
# Headers: X-Hub-Signature-256 for verification
```

## Persistence

### Database Schema
```sql
CREATE TABLE triggers (
    id TEXT PRIMARY KEY,
    type TEXT,
    name TEXT,
    enabled INTEGER,
    config TEXT,
    created_at REAL,
    updated_at REAL
);

CREATE TABLE runs (
    id TEXT PRIMARY KEY,
    workflow_id TEXT,
    trigger_id TEXT,
    trigger_type TEXT,
    status TEXT,
    input_data TEXT,
    output_data TEXT,
    error TEXT,
    started_at REAL,
    completed_at REAL,
    duration_ms REAL,
    plan_id TEXT,
    retry_count INTEGER
);
```

### Save/Load
```python
await scheduler.initialize(db_path="./scheduler.db")
await scheduler.shutdown()  # Auto-saves
```

## Statistics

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

## Best Practices

1. **Idempotent workflows** - Safe to retry
2. **Explicit timeouts** - Prevent hanging
3. **Idempotent webhooks** - Handle duplicates
3. **Monitor run duration** - Alert on anomalies
4. **Graceful shutdown** - Wait for running workflows