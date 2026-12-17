"""VYOM Agent Core - Integrates planner, router, tools, memory, execution."""

from __future__ import annotations

import asyncio
import uuid
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime

from packages.shared.types import (
    ExecutionPlan, ExecutionStep, StepStatus, ToolSpec, ToolPermission,
    ToolResult, ExecutionMode, AgentState, ModelCapability, SecurityPolicy
)
from packages.shared.contracts import ToolManifest, PlannerRequest
from packages.planner import StructuredPlanner, LocalCompiler
from packages.model_router import ModelRouter, create_router_from_env


@dataclass
class AgentConfig:
    """Configuration for agent core."""
    enable_llm_planning: bool = True
    default_mode: ExecutionMode = ExecutionMode.BALANCED
    max_concurrent_steps: int = 4
    step_timeout_seconds: int = 30
    enable_verification: bool = True
    enable_recovery: bool = True
    security_policy: Optional[SecurityPolicy] = None


class AgentCore:
    """Main agent orchestration class.

    Integrates:
    - Structured planner (local + LLM)
    - Model router (multi-provider)
    - Tool registry
    - Execution engine
    - Memory system
    - Security guard
    """

    def __init__(
        self,
        tools: Dict[str, ToolSpec],
        config: Optional[AgentConfig] = None,
        model_router: Optional[ModelRouter] = None,
    ):
        self.tools = tools
        self.config = config or AgentConfig()
        self.model_router = model_router or create_router_from_env()

        # Initialize planner
        self.planner = StructuredPlanner(
            available_tools=tools,
            model_router=self.model_router,
        )

        # Tool manifests for API
        self.tool_manifests = self._create_manifests()

        # Execution state
        self._running_plans: Dict[str, ExecutionPlan] = {}
        self._execution_semaphore = asyncio.Semaphore(self.config.max_concurrent_steps)

    def _create_manifests(self) -> List[ToolManifest]:
        """Create tool manifests from specs."""
        manifests = []
        for name, spec in self.tools.items():
            manifests.append(ToolManifest(
                name=name,
                description=spec.description if hasattr(spec, 'description') else name,
                permission=spec.permission,
                input_schema=spec.input_schema if hasattr(spec, 'input_schema') else {"type": "object"},
                output_schema=spec.output_schema if hasattr(spec, 'output_schema') else {"type": "object"},
                version=getattr(spec, 'version', "1.0"),
                tags=getattr(spec, 'tags', []),
                requires_approval=spec.permission in (ToolPermission.NETWORK, ToolPermission.FILES, ToolPermission.DESKTOP),
                timeout_seconds=getattr(spec, 'timeout_seconds', 30),
                max_retries=getattr(spec, 'max_retries', 2),
                deterministic=getattr(spec, 'deterministic', False),
            ))
        return manifests

    async def initialize(self):
        """Initialize all components."""
        await self.model_router.initialize()

    async def close(self):
        """Cleanup."""
        await self.model_router.close()

    async def create_plan(
        self,
        objective: str,
        source: str = "",
        mode: Optional[ExecutionMode] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> ExecutionPlan:
        """Create execution plan for objective."""
        request = PlannerRequest(
            objective=objective,
            source=source,
            available_tools=self.tool_manifests,
            mode=mode or self.config.default_mode,
            context=context or {},
        )

        plan = await self.planner.plan(request)
        plan.id = plan.id or uuid.uuid4().hex[:12]

        return plan

    async def execute_plan(
        self,
        plan: ExecutionPlan,
        tool_executor: Any,  # Callable that executes tools
        verifier: Optional[Any] = None,
        recovery: Optional[Any] = None,
        progress_callback: Optional[Any] = None
    ) -> ExecutionPlan:
        """Execute plan with parallel optimization, verification, recovery."""
        plan.state = AgentState.EXECUTING
        self._running_plans[plan.id] = plan

        try:
            while plan.has_pending_steps():
                # Get ready parallel groups
                groups = plan.get_parallel_groups()

                for group_name, steps in groups.items():
                    if len(steps) == 1:
                        # Single step
                        await self._execute_step(
                            steps[0], plan, tool_executor, verifier, recovery, progress_callback
                        )
                    else:
                        # Parallel execution
                        await asyncio.gather(*[
                            self._execute_step(s, plan, tool_executor, verifier, recovery, progress_callback)
                            for s in steps
                        ])

                    # Checkpoint after each group
                    if progress_callback:
                        await progress_callback(plan)

                # Check for failed steps needing recovery
                if recovery and plan.has_failed_steps():
                    await recovery.recover(plan, tool_executor, verifier)

            plan.state = AgentState.COMPLETED
            return plan

        except Exception as e:
            plan.state = AgentState.FAILED
            raise
        finally:
            self._running_plans.pop(plan.id, None)

    async def _execute_step(
        self,
        step: ExecutionStep,
        plan: ExecutionPlan,
        tool_executor: Any,
        verifier: Optional[Any],
        recovery: Optional[Any],
        progress_callback: Optional[Any]
    ):
        """Execute single step with retries and verification."""
        if step.status != StepStatus.PENDING:
            return

        step.status = StepStatus.RUNNING

        for attempt in range(step.max_retries + 1):
            try:
                async with self._execution_semaphore:
                    # Execute tool
                    result = await tool_executor(step, plan)

                step.result = result

                # Verify if enabled
                if self.config.enable_verification and verifier and result.status == StepStatus.COMPLETED:
                    verified = await verifier.verify(step, result, plan)
                    if not verified.passed:
                        result.status = StepStatus.FAILED
                        result.error = f"Verification failed: {verified.issues}"
                        if attempt < step.max_retries:
                            continue
                        break

                step.status = StepStatus.COMPLETED
                break

            except Exception as e:
                if attempt < step.max_retries:
                    step.retry_count = attempt + 1
                    await asyncio.sleep(0.5 * (2 ** attempt))  # Exponential backoff
                    continue

                step.status = StepStatus.FAILED
                step.result = ToolResult(
                    tool=step.tool,
                    status=StepStatus.FAILED,
                    error=str(e)
                )
                break

        if progress_callback:
            await progress_callback(plan)

    def get_plan(self, plan_id: str) -> Optional[ExecutionPlan]:
        """Get running plan by ID."""
        return self._running_plans.get(plan_id)

    def get_all_plans(self) -> List[ExecutionPlan]:
        """Get all running plans."""
        return list(self._running_plans.values())

    def get_tool_manifests(self) -> List[ToolManifest]:
        """Get tool manifests for API."""
        return self.tool_manifests

    def get_model_metrics(self) -> Dict[str, Dict]:
        """Get model router metrics."""
        return self.model_router.get_metrics()

    def get_available_models(self) -> List[Dict]:
        """Get available models."""
        return self.model_router.get_available_models()


def create_agent_core(
    tools: Dict[str, ToolSpec],
    config: Optional[AgentConfig] = None
) -> AgentCore:
    """Factory function to create agent core with defaults."""
    return AgentCore(tools=tools, config=config)
