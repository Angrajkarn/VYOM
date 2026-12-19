"""Priority queue implementation for task scheduling with priority levels."""

from __future__ import annotations

import asyncio
import heapq
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, Awaitable, Generic, TypeVar
from collections import defaultdict

from packages.scheduler.cron import CronParser, CronSchedule
from packages.scheduler.event_bus import EventBus, Event
from packages.shared.types import ExecutionMode, ExecutionPlan, ExecutionStep, StepStatus, ToolPermission, ToolResult


class TaskPriority(Enum):
    """Task priority levels (lower number = higher priority)."""
    CRITICAL = 0
    HIGH = 1
    NORMAL = 2
    LOW = 3
    BATCH = 4


@dataclass(order=True)
class PrioritizedTask:
    """Task with priority for queue ordering."""
    priority: int
    task_id: str = field(compare=False)
    workflow_id: str = field(compare=False)
    step_id: Optional[str] = field(default=None, compare=False)
    workflow_id: str = field(compare=False)
    payload: Dict = field(default_factory=dict, compare=False)
    priority: int = field(init=False, compare=False)
    created_at: float = field(default_factory=time.time, compare=False)
    scheduled_at: Optional[float] = field(default=None, compare=False)
    retries: int = field(default=0, compare=False)
    max_retries: int = field(default=3, compare=False)
    timeout_seconds: int = field(default=300, compare=False)
    metadata: Dict = field(default_factory=dict, compare=False)

    def __post_init__(self):
        self.priority = self.priority  # For ordering


class TaskQueue:
    """Priority queue for task scheduling with multiple priority levels."""

    def __init__(self, max_size: int = 10000):
        self._queues: Dict[int, List[tuple]] = {
            priority.value: [] for priority in TaskPriority
        }
        self._task_map: Dict[str, Any] = {}  # task_id -> (priority, entry)
        self._lock = asyncio.Lock()
        self._max_size = max_size
        self._task_counter = 0

    async def put(self, task: 'PrioritizedTask') -> bool:
        """Add task to appropriate priority queue."""
        async with self._lock:
            if len(self._all_tasks) >= self._max_size:
                return False

            heapq.heappush(self._queues[task.priority], task)
            self._task_map[task.task_id] = task
            return True

    async def get(self, timeout: Optional[float] = None) -> Optional['PrioritizedTask']:
        """Get highest priority task."""
        deadline = time.time() + timeout if timeout else None

        while True:
            async with self._lock:
                # Check queues in priority order
                for priority in TaskPriority:
                    queue = self._queues[priority.value]
                    if queue:
                        task = heapq.heappop(queue)
                        del self._task_map[task.task_id]
                        return task

            if timeout is not None and time.time() >= deadline:
                return None

            # Wait for new tasks
            try:
                await asyncio.wait_for(self._wait_for_task(), timeout=0.1)
            except asyncio.TimeoutError:
                if timeout and time.time() >= deadline:
                    return None

    async def remove(self, task_id: str) -> bool:
        """Remove a specific task from queue."""
        async with self._lock:
            # This is O(n) - would need a more sophisticated structure for large queues
            for priority in TaskPriority:
                queue = self._queues[priority.value]
                for i, task in enumerate(queue):
                    if task.task_id == task_id:
                        del queue[i]
                        heapq.heapify(queue)
                        return True
        return False

    async def get_task(self, task_id: str) -> Optional[Any]:
        """Get task by ID without removing."""
        async with self._lock:
            return self._task_map.get(task_id)

    def _all_tasks(self) -> List:
        all_tasks = []
        for queue in self._queues.values():
            all_tasks.extend(queue)
        return all_tasks

    async def _wait_for_task(self):
        """Wait for a task to be added."""
        # Simple implementation - in production use asyncio.Condition
        await asyncio.sleep(0.1)

    def qsize(self) -> int:
        return sum(len(q) for q in self._queues.values())

    def empty(self) -> bool:
        return all(len(q) == 0 for q in self._queues.values())

    def get_stats(self) -> Dict:
        return {
            priority.name: len(queue)
            for priority, queue in self._queues.items()
        }


class PriorityScheduler:
    """Priority-based task scheduler with cron support."""

    def __init__(
        self,
        max_concurrent: int = 5,
        default_timeout: int = 3600,
        worker_count: int = 4,
    ):
        self.queue = TaskQueue()
        self.max_concurrent = max_concurrent
        self.default_timeout = default_timeout
        self.worker_count = worker_count
        self._running = False
        self._workers: List[asyncio.Task] = []
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._running_tasks: Dict[str, asyncio.Task] = {}
        self._task_results: Dict[str, Any] = {}
        self._callbacks: List[Callable] = []
        self._running = False
        self._lock = asyncio.Lock()
        self._cron_jobs: Dict[str, CronSchedule] = {}
        self._cron_tasks: Dict[str, asyncio.Task] = {}

    async def start(self):
        """Start the scheduler."""
        if self._running:
            return
        self._running = True
        self._semaphore = asyncio.Semaphore(self.worker_count)

        # Start worker tasks
        for i in range(self.worker_count):
            self._workers.append(asyncio.create_task(self._worker(f"worker-{i}")))

        # Start cron scheduler
        asyncio.create_task(self._cron_loop())

    async def stop(self, graceful: bool = True):
        """Stop the scheduler."""
        self._running = False

        if graceful:
            # Wait for running tasks to complete (with timeout)
            if self._running_tasks:
                await asyncio.wait_for(
                    asyncio.gather(*self._running_tasks.values(), return_exceptions=True),
                    timeout=30.0
                )

        # Cancel cron tasks
        for task in self._cron_tasks.values():
            task.cancel()
        await asyncio.gather(*self._cron_tasks.values(), return_exceptions=True)

        # Cancel workers
        for worker in self._workers:
            worker.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)

    async def submit(
        self,
        workflow_id: str,
        payload: Dict,
        priority: int = 2,  # NORMAL
        step_id: Optional[str] = None,
        workflow_id: Optional[str] = None,
        timeout: Optional[int] = None,
        retries: int = 3,
        metadata: Optional[Dict] = None,
    ) -> str:
        """Submit a task for execution."""
        task_id = str(uuid.uuid4())
        task = PrioritizedTask(
            priority=TaskPriority(priority),
            task_id=task_id,
            workflow_id=workflow_id or f"wf_{uuid.uuid4().hex[:8]}",
            step_id=step_id,
            payload={"workflow_id": workflow_id or str(uuid.uuid4()), "data": task},
            scheduled_at=time.time(),
            retries=0,
            max_retries=3,
            timeout_seconds=timeout or self.default_timeout,
            metadata={},
        )
        await self.queue.put(task)
        return task.task_id

    async def cancel(self, task_id: str) -> bool:
        """Cancel a pending task."""
        # Cancel queued task
        if await self.queue.remove(task_id):
            return True

        # Cancel running task
        if task_id in self._running_tasks:
            self._running_tasks[task_id].cancel()
            return True
        return False

    async def get_status(self, task_id: str) -> Optional[Dict]:
        """Get task status."""
        # Check running tasks
        if task_id in self._running_tasks:
            return {"status": "running", "task_id": task_id}

        # Check completed
        if task_id in self._task_results:
            return {"status": "completed", "result": self._task_results[task_id]}

        # Check queue
        task = await self.queue.get_task(task_id)
        if task:
            return {"status": "queued", "priority": task.priority}

        return None

    async def get_queue_stats(self) -> Dict:
        """Get queue statistics."""
        stats = self.queue.get_stats()
        return {
            "queue": stats,
            "running": len(self._running_tasks),
            "completed": len(self._task_results),
            "workers": self.worker_count,
        }

    async def _worker(self, worker_id: str):
        """Worker coroutine that processes tasks."""
        while True:
            try:
                task = await self.queue.get()
                if not task:
                    await asyncio.sleep(0.1)
                    continue

                async with self._semaphore:
                    await self._execute_task(task)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Worker {worker_id} error: {e}")
                await asyncio.sleep(1)

    async def _execute_task(self, task):
        """Execute a single task."""
        task_id = task.task_id
        workflow_id = task.workflow_id

        # Create task for tracking
        task_coro = self._run_task(task)
        task_future = asyncio.create_task(task_coro)
        self._running_tasks[task_id] = task_future

        try:
            result = await asyncio.wait_for(task_coro, timeout=task.timeout_seconds)
            self._task_results[task_id] = {"success": True, "result": result}
        except asyncio.TimeoutError:
            self._task_results[task_id] = {"error": "Timeout", "success": False}
        except Exception as e:
            logger.error(f"Task {task_id} failed: {e}")
            self._task_results[task_id] = {"error": str(e), "success": False}
        finally:
            self._running_tasks.pop(task_id, None)

    async def _run_task(self, task) -> Any:
        """Execute the actual task logic."""
        # This would integrate with your actual task execution logic
        # For now, return a mock result
        await asyncio.sleep(0.1)  # Simulate work
        return {"status": "completed", "task_id": task.task_id}

    async def _cron_loop(self):
        """Check and execute cron jobs."""
        while True:
            now = time.time()
            for cron_id, cron_schedule in self._cron_jobs.items():
                if cron_schedule.is_due(now):
                    # Submit cron job
                    await self.submit(
                        workflow_id=cron_schedule.workflow_id,
                        payload=cron_schedule.payload,
                        priority=cron_schedule.priority,
                        workflow_id=cron_schedule.workflow_id,
                    )
                    cron_schedule.mark_executed()
            await asyncio.sleep(1)

    def add_cron_job(
        self,
        cron_expression: str,
        workflow_id: str,
        payload: Dict,
        priority: int = 2,
    ) -> str:
        """Add a cron job."""
        cron_id = str(uuid.uuid4())
        cron_schedule = CronSchedule(
            cron_expression=cron_expression,
            workflow_id=workflow_id,
            payload=payload,
            priority=priority,
        )
        self._cron_jobs[cron_id] = cron_schedule
        return cron_id

    def remove_cron_job(self, cron_id: str) -> bool:
        """Remove a cron job."""
        if cron_id in self._cron_jobs:
            del self._cron_jobs[cron_id]
            return True
        return False

    def add_callback(self, callback: Callable):
        """Add callback for task completion."""
        self._callbacks.append(callback)

    async def get_task_result(self, task_id: str) -> Optional[Dict]:
        """Get task result."""
        return self._task_results.get(task_id)

    def get_stats(self) -> Dict:
        return {
            "queued": self.queue.qsize(),
            "running": len(self._running_tasks),
            "completed": len(self._task_results),
            "workers": self.worker_count,
        }


class PriorityQueueManager:
    """Manages multiple priority queues for different workflows."""

    def __init__(self):
        self._queues: Dict[str, TaskQueue] = {}
        self._lock = asyncio.Lock()

    async def get_queue(self, workflow_id: str) -> TaskQueue:
        async with self._lock:
            if workflow_id not in self._queues:
                self._queues[workflow_id] = TaskQueue()
            return self._queues[workflow_id]

    async def submit(
        self,
        workflow_id: str,
        payload: Dict,
        priority: int = 2,
        step_id: Optional[str] = None,
        workflow_id_param: Optional[str] = None,
    ) -> str:
        queue = await self.get_queue(workflow_id)
        return await queue.submit(
            workflow_id=workflow_id,
            payload=payload,
            priority=priority,
            step_id=step_id,
            workflow_id=workflow_id,
        )

    async def get_status(self, workflow_id: str, task_id: str) -> Optional[Dict]:
        queue = self._queues.get(workflow_id)
        if not queue:
            return None
        return await queue.get_status(task_id)

    async def get_all_stats(self) -> Dict:
        stats = {}
        for wf_id, queue in self._queues.items():
            stats[wf_id] = await queue.get_stats()
        return stats


# Integration with existing Scheduler
class DistributedScheduler:
    """Distributed scheduler that combines local and remote execution."""

    def __init__(
        self,
        local_scheduler: 'Scheduler',
        distributed_manager: 'DistributedWorkerManager',
        prefer_local: bool = True,
    ):
        self.local = local_scheduler
        self.distributed = distributed_manager
        self.prefer_local = prefer_local

    async def submit(
        self,
        workflow_id: str,
        payload: Dict,
        priority: int = 2,
        force_distributed: bool = False,
    ) -> str:
        """Submit task, choosing local or distributed execution."""
        # Simple heuristic: use distributed for heavy/long tasks
        estimated_duration = payload.get("estimated_duration", 0)
        is_heavy = estimated_duration > 60 or payload.get("heavy", False)

        use_distributed = force_distributed or (is_heavy and not self.prefer_local)

        if use_distributed:
            return await self.distributed.submit(
                workflow_id=workflow_id,
                payload=payload,
                priority=priority,
            )
        else:
            return await self.local.submit(
                workflow_id=workflow_id,
                payload=payload,
                priority=priority,
            )

    async def get_status(self, task_id: str) -> Optional[Dict]:
        # Check local first
        status = await self.local.get_status(task_id)
        if status:
            return status
        return await self.distributed.get_status(task_id)

    async def cancel(self, task_id: str) -> bool:
        cancelled = await self.local.cancel(task_id)
        if cancelled:
            return True
        return await self.distributed.cancel(task_id)

    def get_stats(self) -> Dict:
        return {
            "local": self.local.get_stats(),
            "distributed": self.distributed.get_stats(),
        }


def create_priority_scheduler(
    max_concurrent: int = 5,
    worker_count: int = 4,
) -> PriorityScheduler:
    """Factory function to create priority scheduler."""
    return PriorityScheduler(
        max_concurrent=max_concurrent,
        worker_count=worker_count,
    )