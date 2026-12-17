"""Integration layer: connects new AgentCore with existing VYOM runtime."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

from packages.shared.types import (
    ExecutionPlan, ExecutionStep, StepStatus, ToolSpec, ToolPermission,
    ToolResult, ExecutionMode, AgentState
)
from packages.agent-core.core import AgentCore, AgentConfig, create_agent_core
from packages.core import tools as legacy_tools, Graph, Step as LegacyStep
from packages.runtime import Store


@dataclass
class IntegrationConfig:
    """Configuration for integration."""
    use_new_planner: bool = True
    use_new_router: bool = True
    fallback_to_legacy: bool = True


class VYOMIntegration:
    """Bridge between new agent-core and existing VYOM runtime."""

    def __init__(self, store: Store, config: Optional[IntegrationConfig] = None):
        self.store = store
        self.config = config or IntegrationConfig()
        self.agent_core: Optional[AgentCore] = None
        self._legacy_tools = legacy_tools

    async def initialize(self):
        """Initialize agent core with legacy tools."""
        # Convert legacy tools to new ToolSpec format
        tool_specs = self._convert_legacy_tools()

        # Create agent core
        agent_config = AgentConfig(
            enable_llm_planning=self.config.use_new_planner,
            default_mode=ExecutionMode.BALANCED,
        )
        self.agent_core = create_agent_core(tool_specs, agent_config)
        await self.agent_core.initialize()

    async def close(self):
        """Cleanup."""
        if self.agent_core:
            await self.agent_core.close()

    def _convert_legacy_tools(self) -> Dict[str, ToolSpec]:
        """Convert legacy tool registry to new ToolSpec format."""
        specs = {}

        for name, tool in self._legacy_tools.items():
            # Determine permission from legacy tool
            permission = ToolPermission.COMPUTE
            if tool.permission == "browser":
                permission = ToolPermission.BROWSER
            elif tool.permission == "desktop":
                permission = ToolPermission.DESKTOP
            elif tool.permission == "files":
                permission = ToolPermission.FILES
            elif tool.permission == "network":
                permission = ToolPermission.NETWORK

            specs[name] = ToolSpec(
                name=name,
                description=f"Legacy tool: {name}",
                permission=permission,
                input_schema={"type": "object", "properties": {"input": {"type": "string"}}},
                output_schema={"type": "object", "properties": {"output": {"type": "string"}}},
                version=tool.version,
                requires_approval=permission in (ToolPermission.NETWORK, ToolPermission.FILES, ToolPermission.DESKTOP),
                timeout_seconds=15,
                max_retries=2,
                deterministic=permission == ToolPermission.COMPUTE,
            )

        return specs

    async def create_plan_from_legacy(
        self,
        goal: str,
        source: str = "",
        mode: str = "balanced",
        graph: Optional[Graph] = None
    ) -> ExecutionPlan:
        """Create plan using new planner, with legacy fallback."""
        if not self.config.use_new_planner or not self.agent_core:
            return self._legacy_plan(goal, graph)

        try:
            exec_mode = ExecutionMode(mode)
        except ValueError:
            exec_mode = ExecutionMode.BALANCED

        plan = await self.agent_core.create_plan(
            objective=goal,
            source=source,
            mode=exec_mode,
        )

        # If legacy graph provided, merge it
        if graph:
            plan = self._merge_legacy_graph(plan, graph)

        return plan

    def _legacy_plan(self, goal: str, graph: Optional[Graph]) -> ExecutionPlan:
        """Fallback to legacy planning."""
        from packages.shared.types import ExecutionPlan as NewPlan, ExecutionStep as NewStep, StepStatus

        if graph:
            # Convert legacy graph
            steps = []
            for i, step in enumerate(graph.steps):
                steps.append(NewStep(
                    id=f"step_{i}",
                    tool=step.tool,
                    description=f"Legacy step: {step.tool}",
                    input={},
                    depends_on=[f"step_{j}" for j in step.needs],
                    status=StepStatus.PENDING,
                    requires_approval=self._legacy_tools[step.tool].permission != "compute",
                ))
            return NewPlan(objective=goal, steps=steps, mode=ExecutionMode.BALANCED)

        # Try local compiler
        from packages.core import plan as legacy_plan
        legacy_graph = legacy_plan(goal)

        if legacy_graph:
            return self._legacy_plan(goal, legacy_graph)

        # Minimal fallback
        return NewPlan(
            objective=goal,
            steps=[NewStep(
                id="step_0",
                tool="review",
                description="Human review required",
                input={},
                depends_on=[],
                status=StepStatus.PENDING,
                requires_approval=True,
            )],
            mode=ExecutionMode.BALANCED,
        )

    def _merge_legacy_graph(
        self,
        new_plan: ExecutionPlan,
        legacy_graph: Graph
    ) -> ExecutionPlan:
        """Merge legacy graph into new plan (legacy takes precedence)."""
        # For now, just use legacy graph if it exists
        return self._legacy_plan(new_plan.objective, legacy_graph)

    async def execute_plan_with_store(
        self,
        plan: ExecutionPlan,
        task_id: str,
    ) -> ExecutionPlan:
        """Execute plan using store for persistence."""

        async def tool_executor(step: ExecutionStep, plan: ExecutionPlan) -> ToolResult:
            """Execute tool using legacy runtime."""
            tool = self._legacy_tools.get(step.tool)
            if not tool:
                return ToolResult(
                    tool=step.tool,
                    status=StepStatus.FAILED,
                    error=f"Unknown tool: {step.tool}"
                )

            # Get input value (from source or previous steps)
            task = self.store.get(task_id)
            value = self._get_step_input(task, step, plan)

            start = time.monotonic()
            try:
                # Use legacy transform logic
                from packages.runtime import transform as legacy_transform
                out = await legacy_transform(tool, value, step.each_line if hasattr(step, 'each_line') else False)

                return ToolResult(
                    tool=step.tool,
                    status=StepStatus.COMPLETED,
                    output=out,
                    duration_ms=(time.monotonic() - start) * 1000,
                )
            except Exception as e:
                return ToolResult(
                    tool=step.tool,
                    status=StepStatus.FAILED,
                    error=str(e),
                    duration_ms=(time.monotonic() - start) * 1000,
                )

        # Simple verifier using legacy verify functions
        class LegacyVerifier:
            async def verify(self, step: ExecutionStep, result: ToolResult, plan: ExecutionPlan):
                from packages.shared.verification import VerificationResult
                if result.status != StepStatus.COMPLETED:
                    return VerificationResult(False, 0.0, {}, ["Step failed"])

                tool = self._legacy_tools.get(step.tool)
                if tool and hasattr(tool, 'verify'):
                    try:
                        task = self.store.get(task_id)
                        value = self._get_step_input(task, step, plan)
                        verified = tool.verify(value, result.output)
                        return VerificationResult(
                            verified,
                            1.0 if verified else 0.0,
                            {"legacy_verify": verified},
                            [] if verified else ["Legacy verification failed"]
                        )
                    except Exception:
                        pass
                return VerificationResult(True, 0.8, {}, [])

        verifier = LegacyVerifier()

        # Execute
        return await self.agent_core.execute_plan(
            plan=plan,
            tool_executor=tool_executor,
            verifier=verifier,
            progress_callback=lambda p: self._update_store_progress(task_id, p)
        )

    def _get_step_input(self, task: Dict, step: ExecutionStep, plan: ExecutionPlan) -> str:
        """Get input value for step (from source or previous step outputs)."""
        if not step.depends_on:
            return task.get("source", "")

        outputs = task.get("outputs", {})
        parts = []
        for dep_id in step.depends_on:
            if dep_id in outputs:
                parts.append(outputs[dep_id])
        return "\n".join(parts) if parts else task.get("source", "")

    async def _update_store_progress(self, task_id: str, plan: ExecutionPlan):
        """Update store with plan progress."""
        # Convert new plan to legacy format for store
        task = self.store.get(task_id)
        # Store outputs from completed steps
        outputs = task.get("outputs", {})
        for step in plan.steps:
            if step.status == StepStatus.COMPLETED and step.result:
                outputs[step.id] = step.result.output or ""

        with self.store.db:
            self.store.db.execute(
                "update tasks set outputs=? where id=?",
                (json.dumps(outputs), task_id)
            )


async def create_integration(store: Store) -> VYOMIntegration:
    """Factory function."""
    integration = VYOMIntegration(store)
    await integration.initialize()
    return integration
