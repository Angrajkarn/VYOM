"""VYOM Scheduler - Scheduled and event-driven workflow execution."""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set
from pathlib import Path

from packages.shared.types import ExecutionMode, ExecutionPlan, ToolSpec
from packages.shared.contracts import ToolManifest

logger = logging.getLogger(__name__)


class TriggerType(Enum):
    """Trigger types for workflow execution."""
    SCHEDULE = "schedule"          # Cron-based schedule
    WEBHOOK = "webhook"            # HTTP webhook
    EVENT = "event"                # Event bus trigger
    MANUAL = "manual"              # Manual trigger
    FILE_WATCH = "file_watch"      # File system changes
    API_POLL = "api_poll"          # API polling


class WorkflowStatus(Enum):
    """Workflow execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class Trigger:
    """Base trigger configuration."""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    type: TriggerType = TriggerType.MANUAL
    name: str = ""
    enabled: bool = True
    config: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)


@dataclass
class Schedule(Trigger):
    """Cron-based schedule trigger."""
    type: TriggerType = TriggerType.SCHEDULE
    cron_expression: str = ""
    timezone: str = "UTC"
    next_run: Optional[float] = None
    last_run: Optional[float] = None
    run_count: int = 0
    max_runs: Optional[int] = None

    def __post_init__(self):
        self.type = TriggerType.SCHEDULE
        if self.cron_expression:
            self.next_run = self._calculate_next_run()

    def _calculate_next_run(self) -> Optional[float]:
        """Calculate next run time from cron expression."""
        try:
            from croniter import croniter
            base = datetime.now()
            cron = croniter(self.cron_expression, base)
            return cron.get_next(datetime).timestamp()
        except Exception:
            return None


@dataclass
class EventTrigger(Trigger):
    """Event bus trigger."""
    type: TriggerType = TriggerType.EVENT
    event_name: str = ""
    filter_expression: str = ""  # JSONPath filter
    debounce_ms: int = 0

    def __post_init__(self):
        self.type = TriggerType.EVENT


@dataclass
class WebhookTrigger(Trigger):
    """HTTP webhook trigger."""
    type: TriggerType = TriggerType.WEBHOOK
    path: str = ""
    secret: Optional[str] = None
    allowed_ips: List[str] = field(default_factory=list)
    required_headers: Dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        self.type = TriggerType.WEBHOOK


@dataclass
class WorkflowRun:
    """Record of a workflow execution."""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    workflow_id: str = ""
    trigger_id: str = ""
    trigger_type: TriggerType = TriggerType.MANUAL
    status: WorkflowStatus = WorkflowStatus.PENDING
    input_data: Dict[str, Any] = field(default_factory=dict)
    output_data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    started_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None
    duration_ms: float = 0
    plan_id: Optional[str] = None
    retry_count: int = 0


class Scheduler:
    """Scheduler for managing workflow triggers and executions."""

    def __init__(
        self,
        workflow_executor: Optional[Callable] = None,
        max_concurrent: int = 5,
        default_timeout: int = 3600,
    ):
        self.workflow_executor = workflow_executor
        self.max_concurrent = max_concurrent
        self.default_timeout = default_timeout

        self._triggers: Dict[str, Trigger] = {}
        self._workflows: Dict[str, ExecutionPlan] = {}
        self._runs: Dict[str, WorkflowRun] = {}
        self._running: Dict[str, asyncio.Task] = {}
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._running_flag = False
        self._event_bus: Optional["EventBus"] = None

        # Persistence
        self._db_path: Optional[Path] = None

    def set_event_bus(self, event_bus: "EventBus"):
        """Set event bus for event triggers."""
        self._event_bus = event_bus

    async def initialize(self, db_path: Optional[str] = None):
        """Initialize scheduler with optional persistence."""
        if db_path:
            self._db_path = Path(db_path)
            await self._load_from_db()

        # Start scheduler loop
        self._running_flag = True
        asyncio.create_task(self._scheduler_loop())

    async def shutdown(self):
        """Shutdown scheduler gracefully."""
        self._running_flag = False

        # Cancel running workflows
        for task in self._running.values():
            task.cancel()

        await asyncio.gather(*self._running.values(), return_exceptions=True)

        # Save to DB
        if self._db_path:
            await self._save_to_db()

    def register_workflow(self, workflow_id: str, plan: ExecutionPlan):
        """Register a workflow for execution."""
        self._workflows[workflow_id] = plan

    def add_trigger(self, trigger: Trigger) -> str:
        """Add a trigger to the scheduler."""
        trigger.updated_at = time.time()
        self._triggers[trigger.id] = trigger
        return trigger.id

    def remove_trigger(self, trigger_id: str) -> bool:
        """Remove a trigger."""
        if trigger_id in self._triggers:
            del self._triggers[trigger_id]
            return True
        return False

    def enable_trigger(self, trigger_id: str, enabled: bool = True) -> bool:
        """Enable or disable a trigger."""
        if trigger_id in self._triggers:
            self._triggers[trigger_id].enabled = enabled
            self._triggers[trigger_id].updated_at = time.time()
            return True
        return False

    async def trigger_workflow(
        self,
        workflow_id: str,
        trigger_id: str,
        input_data: Optional[Dict[str, Any]] = None,
    ) -> WorkflowRun:
        """Manually trigger a workflow execution."""
        if workflow_id not in self._workflows:
            raise ValueError(f"Workflow {workflow_id} not found")

        run = WorkflowRun(
            workflow_id=workflow_id,
            trigger_id=trigger_id,
            trigger_type=self._triggers.get(trigger_id, Trigger()).type,
            input_data=input_data or {},
        )

        self._runs[run.id] = run
        asyncio.create_task(self._execute_workflow(run))

        return run

    async def _execute_workflow(self, run: WorkflowRun):
        """Execute a workflow run."""
        async with self._semaphore:
            if len(self._running) >= self.max_concurrent:
                # Queue or reject
                pass

            run.status = WorkflowStatus.RUNNING
            run.started_at = time.time()
            task = asyncio.create_task(self._run_with_timeout(run))
            self._running[run.id] = task

            try:
                await task
            except asyncio.CancelledError:
                run.status = WorkflowStatus.CANCELLED
            except Exception as e:
                run.status = WorkflowStatus.FAILED
                run.error = str(e)
            finally:
                self._running.pop(run.id, None)
                run.completed_at = time.time()
                run.duration_ms = (run.completed_at - run.started_at) * 1000

    async def _run_with_timeout(self, run: WorkflowRun):
        """Execute workflow with timeout."""
        workflow = self._workflows.get(run.workflow_id)
        if not workflow:
            raise ValueError("Workflow not found")

        if self.workflow_executor:
            result = await asyncio.wait_for(
                self.workflow_executor(workflow, run.input_data),
                timeout=self.default_timeout,
            )
            run.output_data = result
            run.status = WorkflowStatus.COMPLETED
        else:
            raise RuntimeError("No workflow executor configured")

    async def _scheduler_loop(self):
        """Main scheduler loop for checking scheduled triggers."""
        while self._running_flag:
            try:
                await self._check_schedules()
            except Exception as e:
                logger.error(f"Scheduler loop error: {e}")

            await asyncio.sleep(1)  # Check every second

    async def _check_schedules(self):
        """Check and execute due scheduled triggers."""
        now = time.time()

        for trigger in self._triggers.values():
            if not trigger.enabled:
                continue

            if trigger.type == TriggerType.SCHEDULE:
                schedule = trigger  # type: Schedule
                if schedule.next_run and schedule.next_run <= now:
                    # Check max runs
                    if schedule.max_runs and schedule.run_count >= schedule.max_runs:
                        schedule.enabled = False
                        continue

                    # Execute
                    run = await self.trigger_workflow(
                        workflow_id=schedule.config.get("workflow_id", ""),
                        trigger_id=schedule.id,
                        input_data=schedule.config.get("input_data", {}),
                    )

                    # Update schedule
                    schedule.last_run = now
                    schedule.run_count += 1
                    schedule.next_run = self._calculate_next_run(schedule)
                    schedule.updated_at = now

    def _calculate_next_run(self, schedule: Schedule) -> Optional[float]:
        try:
            from croniter import croniter
            base = datetime.fromtimestamp(schedule.last_run or time.time())
            cron = croniter(schedule.cron_expression, base)
            return cron.get_next(datetime).timestamp()
        except Exception:
            return None

    def get_trigger(self, trigger_id: str) -> Optional[Trigger]:
        return self._triggers.get(trigger_id)

    def list_triggers(self) -> List[Trigger]:
        return list(self._triggers.values())

    def get_run(self, run_id: str) -> Optional[WorkflowRun]:
        return self._runs.get(run_id)

    def list_runs(
        self,
        workflow_id: Optional[str] = None,
        status: Optional[WorkflowStatus] = None,
        limit: int = 100,
    ) -> List[WorkflowRun]:
        runs = list(self._runs.values())

        if workflow_id:
            runs = [r for r in runs if r.workflow_id == workflow_id]
        if status:
            runs = [r for r in runs if r.status == status]

        runs.sort(key=lambda r: r.started_at, reverse=True)
        return runs[:limit]

    def get_stats(self) -> Dict[str, Any]:
        return {
            "total_triggers": len(self._triggers),
            "enabled_triggers": sum(1 for t in self._triggers.values() if t.enabled),
            "total_workflows": len(self._workflows),
            "total_runs": len(self._runs),
            "running": len(self._running),
            "completed": sum(1 for r in self._runs.values() if r.status == WorkflowStatus.COMPLETED),
            "failed": sum(1 for r in self._runs.values() if r.status == WorkflowStatus.FAILED),
            "running_workflows": list(self._running.keys()),
        }

    async def _load_from_db(self):
        """Load triggers, workflows, runs from database."""
        if not self._db_path or not self._db_path.exists():
            return

        try:
            import aiosqlite
            async with aiosqlite.connect(self._db_path) as db:
                # Load triggers
                async with db.execute("SELECT * FROM triggers") as cursor:
                    async for row in cursor:
                        trigger = self._deserialize_trigger(dict(row))
                        self._triggers[trigger.id] = trigger

                # Load runs
                async with db.execute("SELECT * FROM runs ORDER BY started_at DESC LIMIT 1000") as cursor:
                    async for row in cursor:
                        run = self._deserialize_run(dict(row))
                        self._runs[run.id] = run
        except Exception as e:
            logger.error(f"Failed to load from DB: {e}")

    async def _save_to_db(self):
        """Save triggers, workflows, runs to database."""
        if not self._db_path:
            return

        try:
            import aiosqlite
            async with aiosqlite.connect(self._db_path) as db:
                # Create tables
                await db.execute("""
                    CREATE TABLE IF NOT EXISTS triggers (
                        id TEXT PRIMARY KEY,
                        type TEXT,
                        name TEXT,
                        enabled INTEGER,
                        config TEXT,
                        created_at REAL,
                        updated_at REAL
                    )
                """)
                await db.execute("""
                    CREATE TABLE IF NOT EXISTS runs (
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
                    )
                """)

                # Save triggers
                for trigger in self._triggers.values():
                    await db.execute("""
                        INSERT OR REPLACE INTO triggers (id, type, name, enabled, config, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        trigger.id, trigger.type.value, trigger.name,
                        int(trigger.enabled), json.dumps(trigger.config),
                        trigger.created_at, trigger.updated_at,
                    ))

                # Save recent runs (last 1000)
                runs = sorted(self._runs.values(), key=lambda r: r.started_at, reverse=True)[:1000]
                for run in runs:
                    await db.execute("""
                        INSERT OR REPLACE INTO runs (id, workflow_id, trigger_id, trigger_type, status,
                            input_data, output_data, error, started_at, completed_at, duration_ms, plan_id, retry_count)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        run.id, run.workflow_id, run.trigger_id, run.trigger_type.value,
                        run.status.value, json.dumps(run.input_data),
                        json.dumps(run.output_data) if run.output_data else None,
                        run.error, run.started_at, run.completed_at,
                        run.duration_ms, run.plan_id, run.retry_count,
                    ))

                await db.commit()
        except Exception as e:
            logger.error(f"Failed to save to DB: {e}")

    def _deserialize_trigger(self, data: Dict) -> Trigger:
        trigger_type = TriggerType(data["type"])
        if trigger_type == TriggerType.SCHEDULE:
            trigger = Schedule(**data)
        elif trigger_type == TriggerType.EVENT:
            trigger = EventTrigger(**data)
        elif trigger_type == TriggerType.WEBHOOK:
            trigger = WebhookTrigger(**data)
        else:
            trigger = Trigger(**data)
        return trigger

    def _deserialize_run(self, data: Dict) -> WorkflowRun:
        return WorkflowRun(
            id=data["id"],
            workflow_id=data["workflow_id"],
            trigger_id=data["trigger_id"],
            trigger_type=TriggerType(data["trigger_type"]),
            status=WorkflowStatus(data["status"]),
            input_data=json.loads(data["input_data"]),
            output_data=json.loads(data["output_data"]) if data["output_data"] else None,
            error=data["error"],
            started_at=data["started_at"],
            completed_at=data["completed_at"],
            duration_ms=data["duration_ms"],
            plan_id=data["plan_id"],
            retry_count=data["retry_count"],
        )


def create_scheduler(
    workflow_executor: Optional[Callable] = None,
    max_concurrent: int = 5,
    db_path: Optional[str] = None,
) -> Scheduler:
    """Factory function to create scheduler."""
    return Scheduler(workflow_executor, max_concurrent, db_path=db_path)