"""Event bus for VYOM scheduler - Event-driven workflow triggers."""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Awaitable

logger = logging.getLogger(__name__)


@dataclass
class Event:
    """Event emitted to the event bus."""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    name: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    source: str = ""
    correlation_id: Optional[str] = None


@dataclass
class EventSubscription:
    """Subscription to event patterns."""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    pattern: str = ""  # Event name pattern (supports wildcards)
    handler: Callable[[Event], Awaitable[None]] = None
    filter_expression: str = ""  # JSONPath filter
    priority: int = 0  # Higher priority = executed first
    once: bool = False  # Auto-unsubscribe after first match
    created_at: float = field(default_factory=time.time)


class EventBus:
    """Event bus for pub/sub messaging between components."""

    def __init__(self):
        self._subscriptions: Dict[str, List[EventSubscription]] = defaultdict(list)
        self._wildcard_subscriptions: List[EventSubscription] = []
        self._event_history: List[Event] = []
        self._max_history = 10000
        self._running = False
        _lock = asyncio.Lock()

    async def start(self):
        """Start the event bus."""
        self._running = True

    async def stop(self):
        """Stop the event bus."""
        self._running = False

    def subscribe(
        self,
        pattern: str,
        handler: Callable[[Event], Awaitable[None]],
        filter_expression: str = "",
        priority: int = 0,
        once: bool = False,
    ) -> str:
        """Subscribe to events matching a pattern.

        Args:
            pattern: Event name pattern (supports * wildcards)
            handler: Async function to call when event matches
            filter_expression: Optional JSONPath filter on event payload
            priority: Higher priority handlers execute first
            once: If True, unsubscribe after first match

        Returns:
            Subscription ID
        """
        subscription = EventSubscription(
            pattern=pattern,
            handler=handler,
            filter_expression=filter_expression,
            priority=priority,
            once=once,
        )

        if '*' in pattern or '?' in pattern:
            self._wildcard_subscriptions.append(subscription)
            # Sort by priority (highest first)
            self._wildcard_subscriptions.sort(key=lambda s: -s.priority)
        else:
            self._subscriptions[pattern].append(subscription)
            self._subscriptions[pattern].sort(key=lambda s: -s.priority)

        return subscription.id

    def unsubscribe(self, subscription_id: str) -> bool:
        """Unsubscribe by subscription ID."""
        # Check exact matches
        for pattern, subs in self._subscriptions.items():
            for i, sub in enumerate(subs):
                if sub.id == subscription_id:
                    subs.pop(i)
                    return True

        # Check wildcards
        for i, sub in enumerate(self._wildcard_subscriptions):
            if sub.id == subscription_id:
                self._wildcard_subscriptions.pop(i)
                return True

        return False

    async def emit(self, event: Event) -> List[Any]:
        """Emit an event to all matching subscribers.

        Returns:
            List of handler results
        """
        if not self._running:
            return []

        # Add to history
        self._event_history.append(event)
        if len(self._event_history) > self._max_history:
            self._event_history = self._event_history[-self._max_history:]

        # Find matching subscriptions
        handlers = []

        # Exact matches
        if event.name in self._subscriptions:
            handlers.extend(self._subscriptions[event.name])

        # Wildcard matches
        for sub in self._wildcard_subscriptions:
            if self._match_pattern(sub.pattern, event.name):
                handlers.append(sub)

        if not handlers:
            return []

        # Sort by priority
        handlers.sort(key=lambda s: -s.priority)

        # Execute handlers
        results = []
        for sub in handlers:
            try:
                # Check filter
                if sub.filter_expression and not self._match_filter(sub.filter_expression, event.payload):
                    continue

                # Execute handler
                result = await sub.handler(event)
                results.append(result)

                # Handle once subscriptions
                if sub.once:
                    self.unsubscribe(sub.id)

            except Exception as e:
                logger.error(f"Event handler error for {event.name}: {e}")

        return results

    def emit_sync(self, event: Event) -> List[Any]:
        """Emit event synchronously (for non-async handlers)."""
        # Create a task to run async emit
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # Schedule as task
                task = loop.create_task(self.emit(event))
                return []  # Results not available synchronously
            else:
                return loop.run_until_complete(self.emit(event))
        except RuntimeError:
            # No event loop
            return []

    def _match_pattern(self, pattern: str, event_name: str) -> bool:
        """Match event name against pattern with wildcards."""
        if pattern == event_name:
            return True

        # Convert glob pattern to regex
        regex = pattern.replace('.', r'\.').replace('*', '.*').replace('?', '.')
        return bool(re.fullmatch(regex, event_name))

    def _match_filter(self, filter_expression: str, payload: Dict[str, Any]) -> bool:
        """Evaluate JSONPath filter expression against payload."""
        if not filter_expression:
            return True

        try:
            # Simple JSONPath-like evaluation
            # For complex expressions, would use jsonpath-ng
            return self._eval_jsonpath(filter_expression, payload)
        except Exception:
            return False

    def _eval_jsonpath(self, expression: str, data: Any) -> bool:
        """Simple JSONPath evaluation."""
        # This is a simplified implementation
        # For production, use jsonpath-ng library
        if expression.startswith('$.'):
            path = expression[2:].split('.')
            current = data
            for part in path:
                if isinstance(current, dict) and part in current:
                    current = current[part]
                elif isinstance(current, list) and part.isdigit():
                    idx = int(part)
                    if 0 <= idx < len(current):
                        current = current[idx]
                    else:
                        return False
                else:
                    return False
            return bool(current)
        return True

    def get_subscriptions(self, pattern: Optional[str] = None) -> List[EventSubscription]:
        """Get all subscriptions, optionally filtered by pattern."""
        if pattern:
            return self._subscriptions.get(pattern, []) + [
                s for s in self._wildcard_subscriptions if self._match_pattern(s.pattern, pattern)
            ]
        all_subs = list(self._wildcard_subscriptions)
        for subs in self._subscriptions.values():
            all_subs.extend(subs)
        return all_subs

    def get_event_history(
        self,
        name: Optional[str] = None,
        since: Optional[float] = None,
        limit: int = 100,
    ) -> List[Event]:
        """Get event history with optional filters."""
        events = self._event_history

        if name:
            events = [e for e in events if e.name == name]
        if since:
            events = [e for e in events if e.timestamp >= since]

        return events[-limit:]

    def clear_history(self):
        """Clear event history."""
        self._event_history.clear()


# Global event bus instance
_global_event_bus: Optional[EventBus] = None


def get_event_bus() -> EventBus:
    """Get or create global event bus."""
    global _global_event_bus
    if _global_event_bus is None:
        _global_event_bus = EventBus()
    return _global_event_bus


def set_event_bus(bus: EventBus):
    """Set global event bus."""
    global _global_event_bus
    _global_event_bus = bus


# Event handler decorators
def event_handler(pattern: str, **kwargs):
    """Decorator for registering event handlers."""
    def decorator(func: Callable[[Event], Awaitable[None]]):
        bus = get_event_bus()
        bus.subscribe(pattern, func, **kwargs)
        return func
    return decorator


def on_event(name: str, **kwargs):
    """Decorator for exact event name matching."""
    def decorator(func: Callable[[Event], Awaitable[None]]):
        bus = get_event_bus()
        bus.subscribe(name, func, **kwargs)
        return func
    return decorator


# Common event names
class EventNames:
    """Standard event names for VYOM."""

    # Task events
    TASK_CREATED = "task.created"
    TASK_STARTED = "task.started"
    TASK_COMPLETED = "task.completed"
    TASK_FAILED = "task.failed"
    TASK_CANCELLED = "task.cancelled"
    TASK_RETRY = "task.retry"

    # Step events
    STEP_STARTED = "step.started"
    STEP_COMPLETED = "step.completed"
    STEP_FAILED = "step.failed"
    STEP_RETRY = "step.retry"

    # Workflow events
    WORKFLOW_CREATED = "workflow.created"
    WORKFLOW_STARTED = "workflow.started"
    WORKFLOW_COMPLETED = "workflow.completed"
    WORKFLOW_FAILED = "workflow.failed"

    # System events
    SYSTEM_STARTED = "system.started"
    SYSTEM_SHUTDOWN = "system.shutdown"
    SYSTEM_ERROR = "system.error"

    # Resource events
    RESOURCE_LOW = "resource.low"
    RESOURCE_CRITICAL = "resource.critical"

    # Security events
    SECURITY_INJECTION_DETECTED = "security.injection_detected"
    SECURITY_UNAUTHORIZED_ACCESS = "security.unauthorized_access"
    SECURITY_PERMISSION_DENIED = "security.permission_denied"

    # Custom events
    CUSTOM = "custom."