"""Celery worker for distributed task execution."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import signal
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set
from pathlib import Path

from celery import Celery, Task, signals
from celery.result import AsyncResult
from celery.schedules import crontab
from kombu import Queue
from kombu.common import Broadcast

from packages.shared.types import ExecutionPlan, ExecutionStep, StepStatus, ToolResult, ToolSpec, ToolPermission, ExecutionMode, AgentState
from packages.agent_core import create_agent_core
from packages.model_router import create_router_from_env
from packages.planner import StructuredPlanner, LocalCompiler
from packages.verification import DualLayerVerifier, create_default_verifier
from packages.recovery import RecoveryAgent
from packages.security.guard import SecurityGuard, SecurityPolicy

logger = logging.getLogger(__name__)


class TaskPriority(Enum):
    """Task priority levels (lower number = higher priority)."""
    CRITICAL = 0
    HIGH = 1
    NORMAL = 2
    LOW = 3
    BATCH = 4


class WorkerStatus(Enum):
    STARTING = "starting"
    HEALTHY = "healthy"
    BUSY = "busy"
    OVERLOADED = "overloaded"
    SHUTTING_DOWN = "shutting_down"
    STOPPED = "stopped"


@dataclass
class WorkerConfig:
    """Configuration for Celery worker."""
    broker_url: str = "redis://localhost:6379/0"
    result_backend: str = "redis://localhost:6379/1"
    concurrency: int = 4
    max_memory_mb: int = 512
    max_tasks_per_worker: int = 100
    prefetch_multiplier: int = 1
    task_acks_late: bool = True
    worker_prefetch_multiplier: int = 1
    task_time_limit: int = 3600  # 1 hour
    task_soft_time_limit: int = 3000  # 50 minutes
    worker_max_tasks_per_child: int = 50
    worker_max_memory_per_child: int = 200_000  # KB
    queues: List[str] = field(default_factory=lambda: [
        "critical", "high", "normal", "low", "batch", "priority"
    ])
    default_queue: str = "normal"
    enable_utc: bool = True
    timezone: str = "UTC"
    result_expires: int = 86400  # 24 hours
    task_serializer: str = "json"
    result_serializer: str = "json"
    accept_content: List[str] = field(default_factory=lambda: ["json"])
    enable_utc: bool = True
    worker_send_task_events: bool = True
    task_send_sent_event: bool = True
    task_reject_on_worker_lost: bool = True
    task_reject_on_worker_lost: bool = True
    task_reject_on_worker_lost: bool = True
    worker_send_task_events: bool = True
    task_send_sent_event: bool = True
    task_acks_late: bool = True
    task_reject_on_worker_lost: bool = True
    task_reject_on_worker_lost: bool = True
    worker_cancel_long_running_tasks_on_connection_loss: bool = True


@dataclass
class WorkerMetrics:
    """Metrics for worker monitoring."""
    worker_id: str
    status: WorkerStatus = WorkerStatus.STARTING
    started_at: float = field(default_factory=lambda: time.time())
    tasks_processed: int = 0
    tasks_succeeded: int = 0
    tasks_failed: int = 0
    current_task_id: Optional[str] = None
    current_task_started: Optional[float] = None
    memory_mb: float = 0.0
    cpu_percent: float = 0.0
    last_heartbeat: float = field(default_factory=lambda: time.time())
    queues: List[str] = field(default_factory=list)
    tasks_in_queue: Dict[str, int] = field(default_factory=dict)
    avg_task_duration_ms: float = 0.0
    last_task_duration_ms: float = 0.0


class VYOMTask(Task):
    """Custom Celery task with VYOM-specific features."""

    abstract = True
    autoretry_for = (Exception,)
    retry_backoff = True
    retry_backoff_max = 600  # 10 minutes
    retry_jitter = True
    max_retries = 3

    def __call__(self, *args, **kwargs):
        return self.run(*args, **kwargs)

    async def run(self, *args, **kwargs):
        raise NotImplementedError


class VYOMWorkflowTask(Task):
    """Celery task for executing VYOM workflows."""

    abstract = True
    autoretry_for = (Exception,)
    retry_backoff = True
    retry_backoff_max = 600
    retry_jitter = True
    max_retries = 2

    def __init__(self):
        super().__init__()
        self._agent_core = None
        self._planner = None
        self._verifier = None
        self._recovery_agent = None
        self._security_guard = None

    async def _initialize(self):
        if self._agent_core is None:
            from packages.agent_core import create_agent_core
            from packages.model_router import create_router_from_env
            from packages.planner import StructuredPlanner
            from packages.verification import DualLayerVerifier, create_default_verifier
            from packages.recovery import RecoveryAgent
            from packages.security.guard import SecurityGuard, SecurityPolicy

            router = create_router_from_env()
            await router.initialize()

            self._planner = StructuredPlanner(
                available_tools={},  # Will be populated per task
                model_router=router,
            )

            self._verifier = create_default_verifier()
            self._recovery_agent = RecoveryAgent()
            self._security_guard = SecurityGuard(SecurityPolicy())

    def execute_workflow(self, workflow_data: Dict, input_data: Dict) -> Dict:
        """Execute a workflow asynchronously."""
        import asyncio
        return asyncio.run(self._execute_workflow_async(workflow_data, input_data))

    async def _execute_workflow_async(self, workflow_data: Dict, input_data: Dict) -> Dict:
        await self._initialize()

        # Create plan from workflow data
        from packages.planner import StructuredPlanner
        from packages.shared.types import ExecutionPlan, ExecutionMode

        # This would be more complex in reality - simplified for brevity
        plan_id = f"wf_{int(time.time() * 1000)}"

        # Execute via agent core
        from packages.agent_core import AgentCore, AgentConfig, ExecutionMode
        from packages.model_router import create_router_from_env

        router = create_router_from_env()
        await router.initialize()

        agent = create_agent_core(
            tools={},  # Would be populated from workflow
            config=AgentConfig(default_mode=ExecutionMode.BALANCED),
            model_router=router,
        )
        await agent.initialize()

        try:
            plan = await agent.create_plan(
                objective="Execute distributed workflow",
                source="",
                mode=ExecutionMode.BALANCED,
            )

            # Execute with verification and recovery
            from packages.verification import DualLayerVerifier, create_default_verifier
            from packages.recovery import RecoveryAgent

            verifier = create_default_verifier()
            recovery = RecoveryAgent()

            async def tool_executor(step, plan):
                # Execute tool - would integrate with actual tool registry
                pass

            verifier = create_default_verifier()
            recovery = RecoveryAgent()

            plan = await agent.execute_plan(
                plan=plan,
                tool_executor=lambda s, p: asyncio.sleep(0.1) or {"success": True},
                verifier=verifier,
                recovery=recovery,
            )

            return {"status": "completed", "plan_id": plan.id}
        except Exception as e:
            logger.error(f"Workflow execution failed: {e}")
            raise


class PriorityQueue:
    """Priority queue for task scheduling with priority levels."""

    def __init__(self):
        self._queues: Dict[TaskPriority, asyncio.Queue] = {
            priority: asyncio.Queue() for priority in TaskPriority
        }
        self._processing = False

    async def put(self, task: Dict, priority: TaskPriority = TaskPriority.NORMAL):
        """Add task to priority queue."""
        await self._queues[priority].put(task)

    async def get(self) -> tuple[TaskPriority, Dict]:
        """Get highest priority task."""
        for priority in TaskPriority:
            try:
                task = self._queues[priority].get_nowait()
                return priority, task
            except asyncio.QueueEmpty:
                continue
        # Wait for any queue
        for priority in TaskPriority:
            task = await self._queues[priority].get()
            return priority, task

    def qsize(self) -> int:
        return sum(q.qsize() for q in self._queues.values())

    def empty(self) -> bool:
        return all(q.empty() for q in self._queues.values())


class AutoScaler:
    """Auto-scaling manager for Celery workers."""

    def __init__(self, app: Celery, config: WorkerConfig):
        self.app = app
        self.config = config
        self._running = False
        self._monitor_task: Optional[asyncio.Task] = None
        self._min_workers = config.get("min_workers", 1)
        self._max_workers = config.get("max_workers", 10)
        self._scale_up_threshold = config.get("scale_up_threshold", 0.8)
        self._scale_down_threshold = config.get("scale_down_threshold", 0.3)
        self._check_interval = config.get("check_interval", 30)

    async def start(self):
        self._running = True
        self._monitor_task = asyncio.create_task(self._monitor_loop())

    async def stop(self):
        self._running = False
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass

    async def _monitor_loop(self):
        while self._running:
            try:
                await self._check_and_scale()
            except Exception as e:
                logger.error(f"Auto-scaler error: {e}")
            await asyncio.sleep(self._check_interval)

    async def _check_and_scale(self):
        # Inspect queue lengths
        inspect = self.app.control.inspect()
        active_queues = inspect.active_queues() or {}
        total_queued = 0
        active_workers = len(inspect.active() or {})

        for worker, queues in active_queues.items():
            for q in queues:
                # Would need to query queue lengths from Redis
                pass

        # Get queue lengths from Redis
        from redis import asyncio as aioredis
        redis = aioredis.from_url(self.app.conf.broker_url)
        try:
            queue_lengths = {}
            for queue_name in self.app.conf.task_queues:
                length = await redis.llen(queue_name)
                total_queued += length

            # Scaling logic
            if total_queued > 10 and active_workers < self._max_workers:
                # Scale up - would need to signal Kubernetes/ECS to add workers
                logger.info(f"Scale up needed: {total_queued} tasks queued, {active_workers} workers")
            elif total_queued < 2 and active_workers > self._min_workers:
                logger.info(f"Scale down possible: {total_queued} tasks, {active_workers} workers")
        except Exception as e:
            logger.error(f"Scaling check failed: {e}")
        finally:
            await redis.close()


class DistributedWorkerManager:
    """Manages distributed VYOM workers with Celery."""

    def __init__(self, config: Optional[WorkerConfig] = None):
        self.config = config or WorkerConfig()
        self.app = self._create_celery_app()
        self._setup_signals()
        self._setup_queues()
        self._register_tasks()

    def _create_celery_app(self) -> Celery:
        app = Celery("vyom")
        app.conf.update(
            broker_url=self.config.broker_url,
            result_backend=self.config.result_backend,
            task_serializer="json",
            result_serializer="json",
            accept_content=["json"],
            timezone="UTC",
            enable_utc=True,
            task_serializer="json",
            result_serializer="json",
            accept_content=["json"],
            worker_prefetch_multiplier=self.config.worker_prefetch_multiplier,
            task_acks_late=self.config.task_acks_late,
            worker_prefetch_multiplier=self.config.worker_prefetch_multiplier,
            task_acks_late=self.config.task_acks_late,
            task_reject_on_worker_lost=self.config.task_reject_on_worker_lost,
            worker_max_tasks_per_child=self.config.worker_max_tasks_per_child,
            worker_max_memory_per_child=self.config.worker_max_memory_per_child,
            task_time_limit=self.config.task_time_limit,
            task_soft_time_limit=self.config.task_soft_time_limit,
            result_expires=self.config.result_expires,
            task_serializer=self.config.task_serializer,
            result_serializer=self.config.result_serializer,
            accept_content=self.config.accept_content,
            enable_utc=self.config.enable_utc,
            timezone=self.config.timezone,
            task_routes={
                "vyom.workflow.execute": {"queue": "normal"},
                "vyom.workflow.critical": {"queue": "critical"},
                "vyom.workflow.batch": {"queue": "batch"},
                "vyom.task.*": {"queue": "normal"},
            },
            task_queues=(
                Queue("critical", routing_key="critical"),
                Queue("high", routing_key="high"),
                Queue("normal", routing_key="normal"),
                Queue("low", routing_key="low"),
                Queue("batch", routing_key="batch"),
                Queue("priority", routing_key="priority"),
            ),
            beat_schedule={
                "cleanup-old-results": {
                    "task": "vyom.maintenance.cleanup_results",
                    "schedule": crontab(hour=2, minute=0),
                },
                "health-check": {
                    "task": "vyom.monitoring.health_check",
                    "schedule": 30.0,  # Every 30 seconds
                },
                "cleanup-old-checkpoints": {
                    "task": "vyom.maintenance.cleanup_checkpoints",
                    "schedule": crontab(hour=3, minute=0),
                },
            },
        )
        return app

    def _setup_signals(self):
        @signals.worker_init.connect
        def worker_init(**kwargs):
            logger.info("Worker initialized")

        @signals.worker_shutdown.connect
        def worker_shutdown(**kwargs):
            logger.info("Worker shutting down")

        @signals.task_prerun.connect
        def task_prerun(sender=None, task_id=None, task=None, args=None, kwargs=None, **kw):
            logger.debug(f"Task {task.name}[{task_id}] started")

        @signals.task_postrun.connect
        def task_postrun(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, state=None, **kw):
            logger.debug(f"Task {task.name}[{task_id}] finished with state: {state}")

        @signals.task_failure.connect
        def task_failure(sender=None, task_id=None, exception=None, traceback=None, einfo=None, **kw):
            logger.error(f"Task {sender.name}[{task_id}] failed: {exception}")

    def _setup_queues(self):
        """Setup priority queues."""
        pass

    def _register_tasks(self):
        @self.app.task(bind=True, base=VYOMWorkflowTask, name="vyom.workflow.execute")
        def execute_workflow(self, workflow_data: Dict, input_data: Dict) -> Dict:
            return self.execute_workflow(workflow_data, input_data)

        @self.app.task(bind=True, name="vyom.task.execute")
        def execute_tool(self, tool_name: str, params: Dict) -> Dict:
            # Execute a single tool
            from packages.agent_core import create_agent_core
            # Would need actual tool execution
            return {"success": True, "output": {}}

        @self.app.task(name="vyom.monitoring.health_check")
        def health_check():
            return {"status": "healthy", "timestamp": time.time()}

        @self.app.task(name="vyom.maintenance.cleanup_results")
        def cleanup_results():
            # Clean up old results
            pass

        @self.app.task(name="vyom.maintenance.cleanup_checkpoints")
        def cleanup_checkpoints():
            from packages.recovery import CheckpointManager
            cm = CheckpointManager()
            asyncio.run(cm.cleanup_old_checkpoints())

        @self.app.task(name="vyom.monitoring.health_check")
        def health_check():
            return {
                "status": "healthy",
                "timestamp": time.time(),
                "worker_id": os.getpid(),
            }

    def get_app(self) -> Celery:
        return self.app

    async def submit_workflow(
        self,
        workflow_data: Dict,
        input_data: Dict,
        priority: TaskPriority = TaskPriority.NORMAL,
        workflow_id: Optional[str] = None,
    ) -> AsyncResult:
        """Submit workflow for distributed execution."""
        if workflow_id:
            task_id = workflow_id
        else:
            task_id = f"wf_{int(time.time() * 1000)}"

        # Map priority to queue
        queue_map = {
            TaskPriority.CRITICAL: "critical",
            TaskPriority.HIGH: "high",
            TaskPriority.NORMAL: "normal",
            TaskPriority.LOW: "low",
            TaskPriority.BATCH: "batch",
        }

        queue = queue_map.get(priority, "normal")

        # Submit task
        task = self.app.send_task(
            "vyom.workflow.execute",
            args=[workflow_data, input_data],
            queue=queue,
            task_id=task_id,
            priority=priority.value,
            retry=True,
            retry_policy={
                "max_retries": 3,
                "interval_start": 1,
                "interval_step": 2,
                "interval_max": 60,
            },
        )

        return task

    def get_result(self, task_id: str) -> AsyncResult:
        """Get result of a task."""
        return AsyncResult(task_id, app=self.app)

    def get_workflow_status(self, workflow_id: str) -> Dict:
        """Get status of a workflow run."""
        result = AsyncResult(workflow_id, app=self.app)
        return {
            "id": workflow_id,
            "status": result.status,
            "result": result.result if result.ready() else None,
            "traceback": result.traceback if result.failed() else None,
        }

    def cancel_workflow(self, workflow_id: str) -> bool:
        """Cancel a running workflow."""
        self.app.control.revoke(workflow_id, terminate=True)
        return True


def create_distributed_worker(
    broker_url: str = "redis://localhost:6379/0",
    result_backend: str = "redis://localhost:6379/1",
    concurrency: int = 4,
    queues: Optional[List[str]] = None,
) -> Celery:
    """Create a Celery app configured for VYOM distributed workers."""
    config = WorkerConfig(
        broker_url=broker_url,
        result_backend=result_backend,
    )
    manager = DistributedWorkerManager(config)
    app = manager.get_app()
    return app


# Celery entry point for command line
celery_app = create_distributed_worker()

if __name__ == "__main__":
    celery_app.start()