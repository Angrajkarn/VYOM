"""Structured planner combining local compilation with LLM planning."""

from __future__ import annotations

import json
import asyncio
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

from packages.shared.types import (
    ExecutionPlan, ExecutionStep, StepStatus, ToolSpec, ToolPermission, ExecutionMode, ModelCapability
)
from packages.shared.contracts import ToolManifest, PlannerRequest, PlannerResponse
from .compiler import LocalCompiler, create_compiler


@dataclass
class PlannerConfig:
    """Configuration for structured planner."""
    enable_llm_fallback: bool = True
    llm_timeout_seconds: int = 25
    max_plan_steps: int = 12
    require_approval_for_network: bool = True


class StructuredPlanner:
    """Generates optimized execution plans using local compiler + LLM fallback."""

    def __init__(
        self,
        available_tools: Dict[str, ToolSpec],
        model_router: Any = None,  # Will be ModelRouter instance
        config: Optional[PlannerConfig] = None
    ):
        self.tools = available_tools
        self.model_router = model_router
        self.config = config or PlannerConfig()
        self.local_compiler = create_compiler(available_tools)

    async def plan(self, request: PlannerRequest) -> ExecutionPlan:
        """Main planning entry point.

        1. Try local compilation first (fast, deterministic)
        2. Fall back to LLM planner if needed
        3. Optimize and validate the resulting plan
        """
        # Convert request to internal format
        available_manifests = self._to_manifests(request.available_tools)

        # Step 1: Local compilation (instant, no LLM)
        local_plan = self.local_compiler.compile(request.objective, request.source)

        if local_plan and not self._needs_llm_planning(request, local_plan):
            return self._finalize_plan(local_plan, request, compiled_locally=True)

        # Step 2: LLM planning (if enabled and available)
        if self.config.enable_llm_fallback and self.model_router:
            llm_plan = await self._plan_with_llm(request, available_manifests)
            if llm_plan:
                return self._finalize_plan(llm_plan, request, compiled_locally=False)

        # Step 3: Return local plan even if incomplete (caller handles approval)
        if local_plan:
            return self._finalize_plan(local_plan, request, compiled_locally=True)

        # Step 4: Minimal fallback - single review step
        return self._minimal_plan(request)

    def _needs_llm_planning(self, request: PlannerRequest, local_plan: ExecutionPlan) -> bool:
        """Determine if LLM planning would add value."""
        # Deep reasoning mode always uses LLM
        if request.mode == "deep_reasoning":
            return True

        # Local plan missing steps for complex objectives
        if len(local_plan.steps) >= self.config.max_plan_steps:
            return True

        # Check if objective has ambiguous/unmatched parts
        # (simplified - could be more sophisticated)
        return False

    async def _plan_with_llm(
        self,
        request: PlannerRequest,
        available_manifests: List[ToolManifest]
    ) -> Optional[ExecutionPlan]:
        """Generate plan using LLM with structured output."""
        if not self.model_router:
            return None

        # Build prompt with tool schemas and examples
        prompt = self._build_planning_prompt(request, available_manifests)

        # Get routing decision
        routing = await self.model_router.route(
            task_type="planning",
            required_caps=[ModelCapability.TOOL_CALLING, ModelCapability.STRUCTURED_OUTPUT],
            mode=ExecutionMode(request.mode),
            context={"objective": request.objective}
        )

        try:
            # Call model with structured output
            response = await self._call_model_structured(
                routing, prompt, request.mode
            )

            # Parse and validate
            return self._parse_llm_response(response, request)

        except Exception as e:
            # Log and fall back
            print(f"LLM planning failed: {e}")
            return None

    def _build_planning_prompt(
        self,
        request: PlannerRequest,
        available_manifests: List[ToolManifest]
    ) -> str:
        """Build structured planning prompt."""
        tools_desc = []
        for m in available_manifests:
            ex_str = ""
            if m.examples:
                ex_str = f" Example: {json.dumps(m.examples[0])}"
            tools_desc.append(
                f"- {m.name}: {m.description} (permission: {m.permission}){ex_str}"
                f" Input: {json.dumps(m.input_schema.model_dump())}"
            )

        tools_text = "\n".join(tools_desc)

        return f"""You are a precise task planner. Convert the objective into a dependency-aware execution plan.

OBJECTIVE: {request.objective}
SOURCE: {request.source[:500] if request.source else "(none)"}
MODE: {request.mode}

AVAILABLE TOOLS:
{tools_text}

RULES:
1. Output ONLY valid JSON matching the PlannerResponse schema
2. Each step: {{"tool": "name", "description": "...", "depends_on": ["step_0"], "parallel_group": "group_name"}}
3. depends_on: list of step IDs this step depends on (empty = runs first)
4. parallel_group: steps with same group run in parallel (optional)
5. Max {self.config.max_plan_steps} steps
6. Network/file/desktop tools require approval (requires_approval: true)
7. Source tools (network, files) must have empty depends_on
8. Prefer deterministic compute tools when possible

OUTPUT FORMAT:
{{
  "steps": [...],
  "reasoning": "brief explanation",
  "estimated_duration_seconds": 30,
  "warnings": []
}}"""

    async def _call_model_structured(
        self,
        routing: Any,
        prompt: str,
        mode: str
    ) -> Dict[str, Any]:
        """Call model with structured output enforcement."""
        # This will be implemented when ModelRouter is ready
        # For now, return mock to allow testing
        if hasattr(self.model_router, 'call_structured'):
            return await self.model_router.call_structured(
                routing.provider,
                routing.model.name,
                prompt,
                schema=PlannerResponse.model_json_schema()
            )
        raise NotImplementedError("ModelRouter.call_structured not implemented")

    def _parse_llm_response(self, response: Dict, request: PlannerRequest) -> ExecutionPlan:
        """Parse and validate LLM response into ExecutionPlan."""
        planner_resp = PlannerResponse(**response)

        steps = []
        for i, step_data in enumerate(planner_resp.steps):
            tool_name = step_data.get("tool")
            if tool_name not in self.tools:
                continue

            tool_spec = self.tools[tool_name]
            steps.append(ExecutionStep(
                id=f"step_{i}",
                tool=tool_name,
                description=step_data.get("description", ""),
                input=step_data.get("input", {}),
                depends_on=step_data.get("depends_on", []),
                status=StepStatus.PENDING,
                requires_approval=(
                    self.config.require_approval_for_network and
                    tool_spec.permission in (ToolPermission.NETWORK, ToolPermission.FILES, ToolPermission.DESKTOP)
                ),
                parallel_group=step_data.get("parallel_group"),
                timeout_seconds=getattr(tool_spec, 'timeout_seconds', 30),
                max_retries=getattr(tool_spec, 'max_retries', 2),
            ))

        permissions = {self.tools[s.tool].permission for s in steps if s.tool in self.tools}
        mode = self._infer_mode(permissions)

        return ExecutionPlan(
            objective=request.objective,
            steps=steps,
            mode=mode,
            context={
                "source": request.source,
                "compiled_locally": False,
                "llm_reasoning": planner_resp.reasoning,
                "warnings": planner_resp.warnings
            }
        )

    def _minimal_plan(self, request: PlannerRequest) -> ExecutionPlan:
        """Fallback: single review step for human to provide plan."""
        return ExecutionPlan(
            objective=request.objective,
            steps=[ExecutionStep(
                id="step_0",
                tool="review",
                description="Human review required - objective could not be auto-planned",
                input={},
                depends_on=[],
                status=StepStatus.PENDING,
                requires_approval=True,
            )],
            mode=ExecutionMode.BALANCED,
            context={"source": request.source, "compiled_locally": False, "fallback": True}
        )

    def _finalize_plan(
        self,
        plan: ExecutionPlan,
        request: PlannerRequest,
        compiled_locally: bool
    ) -> ExecutionPlan:
        """Final validation and enrichment."""
        # Validate all tools exist
        valid_steps = [s for s in plan.steps if s.tool in self.tools]
        plan.steps = valid_steps

        # Ensure dependencies reference valid steps
        step_ids = {s.id for s in plan.steps}
        for step in plan.steps:
            step.depends_on = [d for d in step.depends_on if d in step_ids]

        # Add metadata
        plan.context.update({
            "compiled_locally": compiled_locally,
            "tool_count": len(plan.steps),
            "has_network": any(
                self.tools[s.tool].permission == ToolPermission.NETWORK
                for s in plan.steps if s.tool in self.tools
            ),
            "has_browser": any(
                self.tools[s.tool].permission == ToolPermission.BROWSER
                for s in plan.steps if s.tool in self.tools
            ),
        })

        return plan

    def _infer_mode(self, permissions: set) -> ExecutionMode:
        if permissions == {ToolPermission.COMPUTE}:
            return ExecutionMode.ULTRA_FAST
        if ToolPermission.BROWSER in permissions or ToolPermission.DESKTOP in permissions:
            return ExecutionMode.COMPUTER_USE
        if ToolPermission.NETWORK in permissions:
            return ExecutionMode.BALANCED
        return ExecutionMode.BALANCED

    def _to_manifests(self, tool_specs: List[ToolManifest]) -> List[ToolManifest]:
        """Convert ToolSpec to ToolManifest."""
        return tool_specs  # Already manifests from API