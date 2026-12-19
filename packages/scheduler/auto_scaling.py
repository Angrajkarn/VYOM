"""Auto-scaling manager for VYOM distributed workers."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Callable, Awaitable
from enum import Enum
from datetime import datetime, timedelta

from packages.scheduler.celery_worker import DistributedWorkerManager, WorkerConfig, WorkerMetrics
from packages.scheduler.priority_queue import PriorityScheduler, TaskPriority

logger = logging.getLogger(__name__)


class ScalingPolicy(Enum):
    """Auto-scaling policies."""
    REACTIVE = "reactive"          # React to queue depth
    PREDICTIVE = "predictive"      # Predict based on patterns
    SCHEDULED = "scheduled"        # Time-based scaling
    HYBRID = "hybrid"              # Combination


class ScalingDirection(Enum):
    UP = "up"
    DOWN = "down"
    NONE = "none"


@dataclass
class ScalingRule:
    """Rule for triggering scaling actions."""
    name: str
    metric_name: str
    threshold_up: float
    threshold_down: float
    direction: ScalingDirection
    cooldown_seconds: int = 300  # 5 minutes
    min_workers: int = 1
    max_workers: int = 10
    enabled: bool = True


@dataclass
class ScalingAction:
    """Action to take when scaling."""
    direction: ScalingDirection
    target_workers: int
    reason: str
    timestamp: float = field(default_factory=lambda: time.time())
    triggered_by: str = ""


@dataclass
class AutoScalingConfig:
    """Configuration for auto-scaling."""
    enabled: bool = True
    policy: ScalingPolicy = ScalingPolicy.HYBRID
    min_workers: int = 1
    max_workers: int = 20
    default_workers: int = 2
    cooldown_seconds: int = 300  # 5 minutes
    evaluation_interval: int = 30  # seconds
    metrics_window: int = 300  # 5 minutes
    scale_up_threshold: float = 0.8  # 80% capacity
    scale_down_threshold: float = 0.3  # 30% capacity
    scale_up_step: int = 1
    scale_down_step: int = 1
    max_scale_up_per_event: int = 3
    max_scale_down_per_event: int = 1
    min_workers_per_queue: Dict[str, int] = field(default_factory=dict)
    max_workers_per_queue: Dict[str, int] = field(default_factory=dict)
    custom_rules: List[Dict] = field(default_factory=list)


class AutoScaler:
    """Auto-scaling manager for VYOM distributed workers."""

    def __init__(
        self,
        worker_manager: 'DistributedWorkerManager',
        config: Optional[AutoScalingConfig] = None,
        metrics_provider: Optional[Callable] = None,
    ):
        self.worker_manager = worker_manager
        self.config = config or AutoScalingConfig()
        self.metrics_provider = metrics_provider or self._default_metrics_provider
        self._running = False
        self._monitor_task: Optional[asyncio.Task] = None
        self._last_scale_time: Dict[str, float] = {}
        self._scale_history: List[Dict] = []
        self._current_workers = 0
        self._desired_workers = 0
        self._lock = asyncio.Lock()

    def _default_metrics_provider(self) -> Dict[str, Any]:
        """Default metrics provider using worker manager stats."""
        stats = self.worker_manager.get_stats()
        queue_stats = self.worker_manager.app.control.inspect().active_queues() or {}

        total_queued = 0
        for worker, queues in queue_stats.items():
            for q in queues:
                total_queued += q.get('messages', 0)

        active_workers = len(self.worker_manager.app.control.inspect().active() or {})

        return {
            "queued_tasks": total_queued,
            "active_workers": active_workers,
            "timestamp": time.time(),
        }

    async def start(self):
        """Start the auto-scaler."""
        if self._running:
            return
        self._running = True
        self._monitor_task = asyncio.create_task(self._monitor_loop())
        logger.info("Auto-scaler started")

    async def stop(self):
        """Stop the auto-scaler."""
        self._running = False
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
        logger.info("Auto-scaler stopped")

    async def _monitor_loop(self):
        """Main monitoring loop."""
        while self._running:
            try:
                await self._evaluate_and_scale()
            except Exception as e:
                logger.error(f"Auto-scaler error: {e}")
            await asyncio.sleep(self.config.evaluation_interval)

    async def _evaluate_and_scale(self):
        """Evaluate metrics and trigger scaling if needed."""
        if not self.config.enabled:
            return

        # Check cooldown
        now = time.time()
        for queue_name, last_scale in self._last_scale_time.items():
            if now - last_scale < self.config.cooldown_seconds:
                return

        # Get current metrics
        metrics = await self.metrics_provider()

        # Calculate desired workers
        desired = await self._calculate_desired_workers(metrics)

        if desired != self._current_workers:
            await self._scale_to(desired, metrics)

    async def _calculate_desired_workers(self, metrics: Dict) -> int:
        """Calculate desired number of workers based on metrics and policy."""
        queued = metrics.get("queued_tasks", 0)
        active = metrics.get("active_workers", 0)

        if self.config.policy == ScalingPolicy.REACTIVE:
            return self._reactive_scaling()
        elif self.config.policy == ScalingPolicy.PREDICTIVE:
            return await self._predictive_scaling()
        elif self.config.policy == ScalingPolicy.SCHEDULED:
            return self._scheduled_scaling()
        else:  # HYBRID
            return self._hybrid_scaling()

    def _reactive_scaling(self) -> int:
        """Reactive scaling based on queue depth."""
        # This would be called with metrics context
        pass

    async def _scale_to(self, target: int, metrics: Dict, reason: str = ""):
        """Scale to target number of workers."""
        async with self._lock:
            target = max(self.config.min_workers, min(self.config.max_workers, target))

            if target == self._current_workers:
                return

            # Check cooldown
            now = time.time()
            last_scale = self._last_scale_time.get("default", 0)
            if time.time() - last_scale < self.config.cooldown_seconds:
                return

            direction = ScalingDirection.UP if target > self._current_workers else ScalingDirection.DOWN

            # Apply step limits
            if direction == ScalingDirection.UP:
                max_target = self._current_workers + self.config.max_scale_up_per_event
                target = min(target, self._current_workers + self.config.max_scale_up_per_event)
            else:
                min_target = self._current_workers - self.config.max_scale_down_per_event
                target = max(target, self._current_workers - self.config.max_scale_down_per_event)

            target = max(self.config.min_workers, min(self.config.max_workers, target))

            if target == self._current_workers:
                return

            # Execute scaling
            try:
                # This would interface with Kubernetes, ECS, Docker Swarm, etc.
                # For now, we adjust Celery worker concurrency
                await self._adjust_worker_concurrency(target)

                self._current_workers = target
                self._last_scale_time["default"] = time.time()

                action = ScalingAction(
                    direction=direction,
                    target_workers=target,
                    reason=f"Scaling {direction.value} to {target} workers. Queue: {metrics.get('queued_tasks', 0)} tasks, {metrics.get('active_workers', 0)} active workers.",
                )
                self._scale_history.append({
                    "action": "scale",
                    "from": self._current_workers,
                    "to": target,
                    "reason": reason,
                    "timestamp": time.time(),
                })

                logger.info(f"Scaled {direction.value} to {target} workers: {self._scale_history[-1]['reason']}")

            except Exception as e:
                logger.error(f"Failed to scale: {e}")

    async def _adjust_worker_concurrency(self, target: int):
        """Adjust Celery worker concurrency."""
        # This would use Celery control commands to adjust concurrency
        # For now, we log the desired change
        self.worker_manager.app.control.pool_grow(target - self.worker_manager.app.control.inspect().stats())
        logger.info(f"Adjusted worker concurrency to {target}")

    def get_status(self) -> Dict:
        return {
            "current_workers": self._current_workers,
            "desired_workers": self._desired_workers,
            "min_workers": self.config.min_workers,
            "max_workers": self.config.max_workers,
            "policy": self.config.policy.value,
            "last_scale": self._last_scale_time,
            "history": self._scale_history[-10:],
        }

    def add_scaling_rule(self, rule: Dict):
        """Add a custom scaling rule."""
        self.config.custom_rules.append(rule)

    def remove_scaling_rule(self, rule_name: str) -> bool:
        """Remove a custom scaling rule."""
        for i, rule in enumerate(self.config.custom_rules):
            if rule.get("name") == rule_name:
                self.config.custom_rules.pop(i)
                return True
        return False


class PredictiveAutoScaler(AutoScaler):
    """Predictive auto-scaler using historical patterns."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._history: List[Dict] = []
        self._pattern_cache: Dict[str, List[float]] = {}

    async def _predictive_scaling(self) -> int:
        """Predictive scaling based on historical patterns."""
        # Analyze historical patterns
        now = datetime.now()
        hour = now.hour
        day_of_week = now.weekday()

        # Look for similar historical patterns
        key = f"{day_of_week}_{hour}"
        if key in self._pattern_cache:
            pattern = self._pattern_cache[key]
            predicted_load = sum(pattern) / len(pattern) if pattern else 0

            # Estimate workers needed
            base_workers = self.config.default_workers
            if predicted_load > 0:
                # Simple linear scaling
                return min(self.config.max_workers, max(self.config.min_workers, int(predicted_load * 2)))

        return self.config.default_workers

    def record_metrics(self, metrics: Dict):
        """Record metrics for pattern learning."""
        now = datetime.now()
        key = f"{now.weekday()}_{now.hour}"
        if key not in self._pattern_cache:
            self._pattern_cache[key] = []
        self._pattern_cache[key].append(metrics.get("queued_tasks", 0))
        # Keep last 100 samples
        if len(self._pattern_cache[key]) > 100:
            self._pattern_cache[key] = self._pattern_cache[key][-100:]


class ScheduledAutoScaler(AutoScaler):
    """Scheduled auto-scaler based on time patterns."""

    def __init__(self, *args, schedule: Dict[str, int] = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.schedule = schedule or {
            "0": 1,    # Midnight - 1 worker
            "6": 2,    # 6 AM - 2 workers
            "9": 4,    # 9 AM - 4 workers
            "12": 6,   # Noon - 6 workers
            "17": 4,   # 5 PM - 4 workers
            "22": 2,   # 10 PM - 2 workers
        }

    async def _scheduled_scaling(self) -> int:
        now = datetime.now()
        current_hour = now.hour

        # Find the most recent schedule entry
        target = self.config.default_workers
        for hour_str, workers in sorted(self.schedule.items()):
            if int(hour_str) <= current_hour:
                target = workers

        return target


class HybridAutoScaler(AutoScaler):
    """Hybrid auto-scaler combining reactive, predictive, and scheduled."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.reactive_scaler = AutoScaler(self.worker_manager, AutoScalingConfig(policy=ScalingPolicy.REACTIVE))
        self.predictive_scaler = PredictiveAutoScaler(self.worker_manager, AutoScalingConfig(policy=ScalingPolicy.PREDICTIVE))
        self.scheduled_scaler = ScheduledAutoScaler(self.worker_manager, AutoScalingConfig(policy=ScalingPolicy.SCHEDULED))

    async def _hybrid_scaling(self) -> int:
        """Combine multiple scaling strategies."""
        reactive = await self.reactive_scaler._reactive_scaling()
        predictive = await self.predictive_scaler._predictive_scaling()
        scheduled = await self.scheduled_scaler._scheduled_scaling()

        # Weighted combination
        weights = {
            "reactive": 0.5,
            "predictive": 0.3,
            "scheduled": 0.2,
        }

        combined = int(
            reactive * weights["reactive"] +
            predictive * weights["predictive"] +
            scheduled * weights["scheduled"]
        )

        return max(self.config.min_workers, min(self.config.max_workers, combined))


def create_auto_scaler(
    worker_manager: 'DistributedWorkerManager',
    policy: ScalingPolicy = ScalingPolicy.HYBRID,
    config: Optional[AutoScalingConfig] = None,
) -> AutoScaler:
    """Factory function to create auto-scaler."""
    if policy == ScalingPolicy.REACTIVE:
        return AutoScaler(worker_manager, config or AutoScalingConfig(policy=ScalingPolicy.REACTIVE))
    elif policy == ScalingPolicy.PREDICTIVE:
        return PredictiveAutoScaler(worker_manager, config or AutoScalingConfig(policy=ScalingPolicy.PREDICTIVE))
    elif policy == ScalingPolicy.SCHEDULED:
        return ScheduledAutoScaler(worker_manager, config or AutoScalingConfig(policy=ScalingPolicy.SCHEDULED))
    else:
        return HybridAutoScaler(worker_manager, config or AutoScalingConfig(policy=ScalingPolicy.HYBRID))