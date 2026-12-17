"""Recovery Agent - Handles failures, retries, checkpointing, alternative strategies."""

from __future__ import annotations

import asyncio
import time
import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, Awaitable
from collections import defaultdict

from packages.shared.types import ExecutionPlan, ExecutionStep, StepStatus, ToolPermission
from packages.shared.contracts import ToolManifest


class RecoveryStrategy(Enum):
    """Recovery strategy types."""
    RETRY = "retry"                           # Simple retry with backoff
    ALTERNATIVE_SELECTOR = "alt_selector"     # Try different selector
    ALTERNATIVE_STRATEGY = "alt_strategy"     # Switch browser strategy
    CHECKPOINT_RESTORE = "checkpoint"         # Restore from checkpoint
    MANUAL_INTERVENTION = "manual"            # Escalate to human
    SKIP_STEP = "skip"                        # Skip non-critical step
    REPLAN = "replan"                         # Replan from current state


@dataclass
class RecoveryResult:
    """Result of recovery attempt."""
    success: bool
    strategy_used: RecoveryStrategy
    message: str
    new_step: Optional[ExecutionStep] = None
    modified_plan: Optional[ExecutionPlan] = None


class RecoveryAgent:
    """Handles step failures with multiple recovery strategies."""

    def __init__(
        self,
        browser_engine: Optional[Any] = None,
        verifier: Optional[Any] = None,
        planner: Optional[Any] = None,
        max_retries: int = 3,
        retry_base_delay: float = 0.5,
        max_retry_delay: float = 30.0,
    ):
        self.browser_engine = browser_engine
        self.verifier = verifier
        self.planner = planner
        self.max_retries = max_retries
        self.retry_base_delay = retry_base_delay
        self.max_retry_delay = max_retry_delay

        # Recovery history
        self._recovery_history: Dict[str, List[Dict]] = defaultdict(list)
        self._selector_alternatives: Dict[str, List[str]] = defaultdict(list)

        # Strategy handlers
        self._strategies = {
            RecoveryStrategy.RETRY: self._retry_strategy,
            RecoveryStrategy.ALTERNATIVE_SELECTOR: self._alternative_selector_strategy,
            RecoveryStrategy.ALTERNATIVE_STRATEGY: self._alternative_strategy_strategy,
            RecoveryStrategy.CHECKPOINT_RESTORE: self._checkpoint_restore_strategy,
            RecoveryStrategy.SKIP_STEP: self._skip_step_strategy,
            RecoveryStrategy.REPLAN: self._replan_strategy,
        }

    async def recover(
        self,
        step: ExecutionStep,
        plan: ExecutionPlan,
        error: Exception,
        context: Dict[str, Any],
    ) -> RecoveryResult:
        """Attempt to recover from step failure."""
        step_id = step.id
        plan_id = plan.id

        # Record failure
        self._record_failure(plan_id, step_id, error)

        # Determine applicable strategies
        strategies = self._select_strategies(step, error, context)

        for strategy in strategies:
            handler = self._strategies.get(strategy)
            if not handler:
                continue

            try:
                result = await handler(step, plan, error, context)
                if result.success:
                    self._record_recovery(plan_id, step_id, strategy, True)
                    return result
                else:
                    self._record_recovery(plan_id, step_id, strategy, False)
            except Exception as e:
                self._record_recovery(plan_id, step_id, strategy, False, str(e))

        # All strategies exhausted
        return RecoveryResult(
            success=False,
            strategy_used=RecoveryStrategy.MANUAL_INTERVENTION,
            message=f"All recovery strategies exhausted for step {step_id}. Manual intervention required.",
        )

    def _select_strategies(
        self,
        step: ExecutionStep,
        error: Exception,
        context: Dict[str, Any],
    ) -> List[RecoveryStrategy]:
        """Select applicable recovery strategies based on error type and step."""
        strategies = []

        error_msg = str(error).lower()
        error_type = type(error).__name__

        # Always try retry first (unless max retries exceeded)
        if step.retry_count < self.max_retries:
            strategies.append(RecoveryStrategy.RETRY)

        # Network/timeout errors -> alternative strategy
        if any(e in error_msg for e in ["timeout", "connection", "network", "unreachable"]):
            if step.tool_permission in (ToolPermission.BROWSER, ToolPermission.NETWORK):
                strategies.append(RecoveryStrategy.ALTERNATIVE_STRATEGY)

        # Selector/element not found -> alternative selector
        if any(e in error_msg for e in ["not found", "selector", "element", "no such element"]):
            if step.tool_permission == ToolPermission.BROWSER:
                strategies.append(RecoveryStrategy.ALTERNATIVE_SELECTOR)

        # Verification failed -> try alternative approach
        if "verification" in error_msg or "verify" in error_msg:
            strategies.append(RecoveryStrategy.ALTERNATIVE_STRATEGY)

        # Checkpoint restore for any recoverable error
        if context.get("has_checkpoint", False):
            strategies.append(RecoveryStrategy.CHECKPOINT_RESTORE)

        # Skip for non-critical steps
        if not step.depends_on and step.tool_permission == ToolPermission.COMPUTE:
            strategies.append(RecoveryStrategy.SKIP_STEP)

        # Replan as last resort (if planner available)
        if self.planner:
            strategies.append(RecoveryStrategy.REPLAN)

        return strategies

    async def _retry_strategy(
        self,
        step: ExecutionStep,
        plan: ExecutionPlan,
        error: Exception,
        context: Dict[str, Any],
    ) -> RecoveryResult:
        """Simple retry with exponential backoff."""
        delay = min(
            self.retry_base_delay * (2 ** step.retry_count),
            self.max_retry_delay
        )

        await asyncio.sleep(delay)
        step.retry_count += 1

        return RecoveryResult(
            success=True,
            strategy_used=RecoveryStrategy.RETRY,
            message=f"Retry {step.retry_count}/{self.max_retries} after {delay:.1f}s delay",
        )

    async def _alternative_selector_strategy(
        self,
        step: ExecutionStep,
        plan: ExecutionPlan,
        error: Exception,
        context: Dict[str, Any],
    ) -> RecoveryResult:
        """Try alternative selectors for the same action."""
        if not self.browser_engine or not hasattr(self.browser_engine, 'heal_selector'):
            return RecoveryResult(
                success=False,
                strategy_used=RecoveryStrategy.ALTERNATIVE_SELECTOR,
                message="Browser engine doesn't support selector healing",
            )

        # Get current selector
        current_selector = step.input.get("selector") or step.selector
        if not current_selector:
            return RecoveryResult(
                success=False,
                strategy_used=RecoveryStrategy.ALTERNATIVE_SELECTOR,
                message="No selector to heal",
            )

        # Try to get healed selector
        # Note: would need actual page context
        healed = await self.browser_engine.heal_selector(None, current_selector)

        if healed and healed != current_selector:
            # Create new step with healed selector
            new_step = ExecutionStep(
                id=step.id,
                tool=step.tool,
                description=step.description,
                input={**step.input, "selector": healed},
                depends_on=step.depends_on,
                status=StepStatus.PENDING,
                retry_count=0,
            )

            return RecoveryResult(
                success=True,
                strategy_used=RecoveryStrategy.ALTERNATIVE_SELECTOR,
                message=f"Healed selector: {current_selector} -> {healed}",
                new_step=new_step,
            )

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

            return RecoveryResult(
                success=True,
                strategy_used=RecoveryStrategy.ALTERNATIVE_SELECTOR,
                message=f"Trying alternative selector: {alt}",
                new_step=new_step,
            )

        return RecoveryResult(
            success=False,
            strategy_used=RecoveryStrategy.ALTERNATIVE_SELECTOR,
            message="No alternative selectors available",
        )

    async def _alternative_strategy_strategy(
        self,
        step: ExecutionStep,
        plan: ExecutionPlan,
        error: Exception,
        context: Dict[str, Any],
    ) -> RecoveryResult:
        """Switch to alternative browser strategy."""
        if not self.browser_engine:
            return RecoveryResult(
                success=False,
                strategy_used=RecoveryStrategy.ALTERNATIVE_STRATEGY,
                message="No browser engine available",
            )

        # This would signal the browser engine to try next strategy
        # For now, return success to trigger re-execution with different strategy
        return RecoveryResult(
            success=True,
            strategy_used=RecoveryStrategy.ALTERNATIVE_STRATEGY,
            message="Switching to next browser strategy",
        )

    async def _checkpoint_restore_strategy(
        self,
        step: ExecutionStep,
        plan: ExecutionPlan,
        error: Exception,
        context: Dict[str, Any],
    ) -> RecoveryResult:
        """Restore from checkpoint."""
        checkpoint_mgr = context.get("checkpoint_manager")
        if not checkpoint_mgr:
            return RecoveryResult(
                success=False,
                strategy_used=RecoveryStrategy.CHECKPOINT_RESTORE,
                message="No checkpoint manager available",
            )

        # Restore plan state from last checkpoint
        restored = await checkpoint_mgr.restore(plan.id)
        if restored:
            return RecoveryResult(
                success=True,
                strategy_used=RecoveryStrategy.CHECKPOINT_RESTORE,
                message="Restored from checkpoint",
                modified_plan=restored,
            )

        return RecoveryResult(
            success=False,
            strategy_used=RecoveryStrategy.CHECKPOINT_RESTORE,
            message="No valid checkpoint found",
        )

    async def _skip_step_strategy(
        self,
        step: ExecutionStep,
        plan: ExecutionPlan,
        error: Exception,
        context: Dict[str, Any],
    ) -> RecoveryResult:
        """Skip non-critical step."""
        # Check if step is truly skippable (no dependents)
        has_dependents = any(step.id in s.depends_on for s in plan.steps)

        if has_dependents:
            return RecoveryResult(
                success=False,
                strategy_used=RecoveryStrategy.SKIP_STEP,
                message="Step has dependents, cannot skip",
            )

        step.status = StepStatus.SKIPPED
        return RecoveryResult(
            success=True,
            strategy_used=RecoveryStrategy.SKIP_STEP,
            message=f"Skipped non-critical step {step.id}",
        )

    async def _replan_strategy(
        self,
        step: ExecutionStep,
        plan: ExecutionPlan,
        error: Exception,
        context: Dict[str, Any],
    ) -> RecoveryResult:
        """Replan from current state."""
        if not self.planner:
            return RecoveryResult(
                success=False,
                strategy_used=RecoveryStrategy.REPLAN,
                message="No planner available for replanning",
            )

        try:
            # Build context for replanning
            completed_steps = [s for s in plan.steps if s.status == StepStatus.COMPLETED]
            remaining_objective = plan.objective

            # Could use completed step outputs to inform replan
            # For now, return signal to replan
            return RecoveryResult(
                success=True,
                strategy_used=RecoveryStrategy.REPLAN,
                message="Replanning required",
            )
        except Exception as e:
            return RecoveryResult(
                success=False,
                strategy_used=RecoveryStrategy.REPLAN,
                message=f"Replan failed: {e}",
            )

    def _record_failure(self, plan_id: str, step_id: str, error: Exception):
        """Record failure for analysis."""
        self._recovery_history[plan_id].append({
            "step_id": step_id,
            "error": str(error),
            "error_type": type(error).__name__,
            "timestamp": time.time(),
            "type": "failure",
        })

    def _record_recovery(
        self,
        plan_id: str,
        step_id: str,
        strategy: RecoveryStrategy,
        success: bool,
        error: Optional[str] = None,
    ):
        """Record recovery attempt."""
        self._recovery_history[plan_id].append({
            "step_id": step_id,
            "strategy": strategy.value,
            "success": success,
            "error": error,
            "timestamp": time.time(),
            "type": "recovery",
        })

    def get_recovery_stats(self, plan_id: str) -> Dict[str, Any]:
        """Get recovery statistics for a plan."""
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
        """Add alternative selector for healing."""
        self._selector_alternatives[original].append(alternative)