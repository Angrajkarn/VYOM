"""Tests for VYOM Structured Planner."""

import pytest
from packages.planner import StructuredPlanner, LocalCompiler
from packages.shared.types import ToolSpec, ToolPermission, ExecutionMode


def create_test_tools() -> dict:
    """Create test tool specifications."""
    return {
        "count": ToolSpec(
            name="count",
            description="Count words, lines, characters",
            permission=ToolPermission.COMPUTE,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            deterministic=True,
        ),
        "deduplicate": ToolSpec(
            name="deduplicate",
            description="Remove duplicate lines",
            permission=ToolPermission.COMPUTE,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            deterministic=True,
        ),
        "sort": ToolSpec(
            name="sort",
            description="Sort lines alphabetically",
            permission=ToolPermission.COMPUTE,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            deterministic=True,
        ),
        "keywords": ToolSpec(
            name="keywords",
            description="Extract top keywords",
            permission=ToolPermission.COMPUTE,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            deterministic=True,
        ),
        "snapshot": ToolSpec(
            name="snapshot",
            description="Capture page screenshot",
            permission=ToolPermission.BROWSER,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
        ),
        "research": ToolSpec(
            name="research",
            description="Research approved URLs",
            permission=ToolPermission.NETWORK,
            input_schema={"type": "object"},
            output_schema={"type": "object"},
        ),
    }


class TestLocalCompiler:
    """Tests for local keyword compiler."""

    def setup_method(self):
        self.tools = create_test_tools()
        self.compiler = LocalCompiler(self.tools)

    def test_single_compute_tool(self):
        """Test compiling single compute operation."""
        plan = self.compiler.compile("count the words")
        assert plan is not None
        assert len(plan.steps) == 1
        assert plan.steps[0].tool == "count"
        assert plan.mode == ExecutionMode.ULTRA_FAST

    def test_sequential_operations(self):
        """Test compiling sequential operations with 'then'."""
        plan = self.compiler.compile("deduplicate then sort then count")
        assert plan is not None
        assert len(plan.steps) == 3
        assert plan.steps[0].tool == "deduplicate"
        assert plan.steps[1].tool == "sort"
        assert plan.steps[2].tool == "count"
        # Check dependencies
        assert plan.steps[1].depends_on == ["step_0"]
        assert plan.steps[2].depends_on == ["step_0", "step_1"]

    def test_parallel_operations_same_stage(self):
        """Test multiple operations in same stage run in parallel."""
        plan = self.compiler.compile("count and sort and keywords")
        assert plan is not None
        assert len(plan.steps) == 3
        # All should have same parallel_group (compute)
        groups = {s.parallel_group for s in plan.steps}
        assert "compute" in groups

    def test_network_tool_requires_approval(self):
        """Test network tools marked for approval."""
        plan = self.compiler.compile("research then count")
        assert plan is not None
        research_step = next(s for s in plan.steps if s.tool == "research")
        assert research_step.requires_approval is True

    def test_browser_tool_mode(self):
        """Test browser tools set COMPUTER_USE mode."""
        plan = self.compiler.compile("snapshot then count")
        assert plan is not None
        assert plan.mode == ExecutionMode.COMPUTER_USE

    def test_unknown_operation_returns_none(self):
        """Test unknown operations return None (needs LLM)."""
        plan = self.compiler.compile("do something unknown then count")
        assert plan is None

    def test_arrow_separator(self):
        """Test → separator works."""
        plan = self.compiler.compile("deduplicate → sort")
        assert plan is not None
        assert len(plan.steps) == 2


class TestStructuredPlanner:
    """Tests for structured planner (without LLM)."""

    def setup_method(self):
        self.tools = create_test_tools()
        self.planner = StructuredPlanner(self.tools, model_router=None)

    def test_local_compilation_works(self):
        """Test planner uses local compiler when possible."""
        import asyncio

        async def run_test():
            from packages.shared.contracts import PlannerRequest, ToolManifest

            manifests = [
                ToolManifest(
                    name=name,
                    description=spec.description,
                    permission=spec.permission,
                    input_schema={"type": "object"},
                    output_schema={"type": "object"},
                )
                for name, spec in self.tools.items()
            ]

            request = PlannerRequest(
                objective="deduplicate then sort and count",
                source="test",
                available_tools=manifests,
                mode="balanced",
            )

            plan = await self.planner.plan(request)
            assert plan is not None
            assert len(plan.steps) == 3
            assert plan.context.get("compiled_locally") is True

        asyncio.run(run_test())

    def test_fallback_to_review(self):
        """Test fallback to review step for unknown objectives."""
        import asyncio

        async def run_test():
            from packages.shared.contracts import PlannerRequest, ToolManifest

            manifests = [
                ToolManifest(
                    name=name,
                    description=spec.description,
                    permission=spec.permission,
                    input_schema={"type": "object"},
                    output_schema={"type": "object"},
                )
                for name, spec in self.tools.items()
            ]

            request = PlannerRequest(
                objective="completely unknown operation",
                source="test",
                available_tools=manifests,
                mode="balanced",
            )

            plan = await self.planner.plan(request)
            assert plan is not None
            assert len(plan.steps) == 1
            assert plan.steps[0].tool == "review"

        asyncio.run(run_test())


class TestExecutionPlan:
    """Tests for ExecutionPlan functionality."""

    def setup_method(self):
        self.tools = create_test_tools()

    def test_get_ready_steps(self):
        """Test getting steps ready to execute."""
        from packages.shared.types import ExecutionPlan, ExecutionStep, StepStatus

        plan = ExecutionPlan(
            objective="test",
            steps=[
                ExecutionStep(id="step_0", tool="count", description="Count words", depends_on=[]),
                ExecutionStep(id="step_1", tool="sort", description="Sort lines", depends_on=["step_0"]),
                ExecutionStep(id="step_2", tool="deduplicate", description="Remove duplicates", depends_on=["step_0"]),
                ExecutionStep(id="step_3", tool="keywords", description="Extract keywords", depends_on=["step_1", "step_2"]),
            ]
        )

        # Initially only step_0 ready
        ready = plan.get_ready_steps()
        assert len(ready) == 1
        assert ready[0].id == "step_0"

        # Complete step_0
        plan.steps[0].status = StepStatus.COMPLETED
        ready = plan.get_ready_steps()
        assert len(ready) == 2
        assert {s.id for s in ready} == {"step_1", "step_2"}

        # Complete step_1 and step_2
        plan.steps[1].status = StepStatus.COMPLETED
        plan.steps[2].status = StepStatus.COMPLETED
        ready = plan.get_ready_steps()
        assert len(ready) == 1
        assert ready[0].id == "step_3"

    def test_parallel_groups(self):
        """Test parallel group detection."""
        from packages.shared.types import ExecutionPlan, ExecutionStep, StepStatus

        plan = ExecutionPlan(
            objective="test",
            steps=[
                ExecutionStep(id="step_0", tool="count", description="Count words", depends_on=[], parallel_group="compute"),
                ExecutionStep(id="step_1", tool="sort", description="Sort lines", depends_on=[], parallel_group="compute"),
                ExecutionStep(id="step_2", tool="deduplicate", description="Remove duplicates", depends_on=["step_0", "step_1"]),
            ]
        )

        groups = plan.get_parallel_groups()
        assert "compute" in groups
        assert len(groups["compute"]) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
