"""Local keyword-based compiler for deterministic planning."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

from packages.shared.types import (
    ExecutionPlan, ExecutionStep, StepStatus, ToolSpec, ToolPermission, ExecutionMode
)
from packages.shared.contracts import ToolManifest


@dataclass
class CompiledStep:
    tool: str
    description: str
    depends_on: List[str]
    parallel_group: Optional[str] = None


class LocalCompiler:
    """Fast deterministic planner using keyword matching.

    Compiles natural language objectives into ExecutionPlan without LLM calls.
    """

    # Tool patterns: (regex_pattern, tool_name, description, permission, parallel_group_hint)
    PATTERNS = [
        # Compute tools (deterministic, can run in parallel)
        (r"\b(dedup(?:licate)?|duplicate|unique|remove duplicates?)\b", "deduplicate", "Remove duplicate lines", ToolPermission.COMPUTE, "compute"),
        (r"\b(sort|alphabetize|order)\b", "sort", "Sort lines alphabetically", ToolPermission.COMPUTE, "compute"),
        (r"\b(count|stats|statistics)\b", "count", "Count words, lines, characters", ToolPermission.COMPUTE, "compute"),
        (r"\b(keywords?|frequen|top words?)\b", "keywords", "Extract top keywords", ToolPermission.COMPUTE, "compute"),
        (r"\b(checksum|hash|sha256)\b", "checksum", "Compute SHA256 hash", ToolPermission.COMPUTE, "compute"),
        (r"\b(links?|urls?)\b", "links", "Extract URLs from text", ToolPermission.COMPUTE, "compute"),
        (r"\b(headings?|outline)\b", "headings", "Extract markdown headings", ToolPermission.COMPUTE, "compute"),

        # Browser tools (need sequential or careful parallel)
        (r"\b(snapshot|accessibility|a11y)\b", "snapshot", "Capture page screenshot + accessibility tree", ToolPermission.BROWSER, "browser"),
        (r"\b(html|browser|dom)\b", "html", "Extract H1-H3 from HTML", ToolPermission.BROWSER, "browser"),

        # Network/tools requiring approval
        (r"\b(research|search|scrape)\b", "research", "Research approved URLs", ToolPermission.NETWORK, "network"),
        (r"\b(page|fetch|visit)\b", "page", "Fetch exact public URL", ToolPermission.NETWORK, "network"),
        (r"\b(github|repo)\b", "github", "Get GitHub repository metadata", ToolPermission.NETWORK, "network"),

        # File/desktop tools
        (r"\b(file|read|load)\b", "file", "Read file from inbox", ToolPermission.FILES, "files"),
        (r"\b(desktop|mousepad|preview)\b", "desktop", "Preview text in isolated desktop", ToolPermission.DESKTOP, "desktop"),
        (r"\b(ocr|tesseract)\b", "ocr", "OCR PNG to text", ToolPermission.FILES, "files"),

        # Control flow
        (r"\b(review|approval|approve)\b", "review", "Pause for human approval", ToolPermission.COMPUTE, "control"),
    ]

    def __init__(self, available_tools: Dict[str, ToolSpec]):
        self.tools = available_tools
        self._compiled_patterns = [(re.compile(p, re.IGNORECASE), name, desc, perm, pg)
                                    for p, name, desc, perm, pg in self.PATTERNS
                                    if name in available_tools]

    def compile(self, objective: str, source: str = "") -> Optional[ExecutionPlan]:
        """Compile objective into ExecutionPlan.

        Returns None if objective cannot be fully compiled (needs LLM planner).
        """
        # Split by "then" or "→" for sequential stages
        stages = re.split(r"\bthen\b|→", objective.lower())

        all_steps: List[CompiledStep] = []
        stage_start_indices: List[int] = []

        for stage_idx, stage in enumerate(stages):
            stage = stage.strip()
            if not stage:
                continue

            # Find all matching tools in this stage
            hits = []
            for pattern, tool_name, desc, perm, pg in self._compiled_patterns:
                matches = list(pattern.finditer(stage))
                for m in matches:
                    hits.append((m.start(), tool_name, desc, perm, pg))

            if not hits:
                # Unknown operation in this stage - cannot compile locally
                return None

            # Sort by position in text
            hits.sort(key=lambda x: x[0])

            # Determine dependencies: current stage depends on ALL previous stages' steps
            stage_start = len(all_steps)
            stage_start_indices.append(stage_start)

            for _, tool_name, desc, perm, pg in hits:
                # Dependencies: all steps from ALL previous stages
                deps = []
                if stage_idx > 0:
                    # Depend on all steps from all previous stages (0 to stage_start)
                    deps = [f"step_{i}" for i in range(0, stage_start)]

                step_id = f"step_{len(all_steps)}"
                all_steps.append(CompiledStep(
                    tool=tool_name,
                    description=desc,
                    depends_on=deps,
                    parallel_group=pg if len(hits) > 1 else None
                ))

        if not all_steps:
            return None

        # Convert to ExecutionPlan
        plan_steps = []
        for i, cs in enumerate(all_steps):
            plan_steps.append(ExecutionStep(
                id=f"step_{i}",
                tool=cs.tool,
                description=cs.description,
                input={},  # Filled at runtime
                depends_on=[d for d in cs.depends_on],
                status=StepStatus.PENDING,
                requires_approval=self.tools[cs.tool].permission in (ToolPermission.NETWORK, ToolPermission.FILES, ToolPermission.DESKTOP),
                parallel_group=cs.parallel_group,
                timeout_seconds=self.tools[cs.tool].timeout_seconds if hasattr(self.tools[cs.tool], 'timeout_seconds') else 30,
                max_retries=self.tools[cs.tool].max_retries if hasattr(self.tools[cs.tool], 'max_retries') else 2,
            ))

        # Determine mode from tools used
        permissions = {self.tools[s.tool].permission for s in all_steps}
        mode = self._infer_mode(permissions)

        return ExecutionPlan(
            objective=objective,
            steps=plan_steps,
            mode=mode,
            context={"source": source, "compiled_locally": True}
        )

    def _step_id_to_index(self, step_id: str, all_steps: List[CompiledStep]) -> int:
        """Convert step_N to index."""
        try:
            return int(step_id.split("_")[1])
        except (ValueError, IndexError):
            return 0

    def _infer_mode(self, permissions: set) -> ExecutionMode:
        if permissions == {ToolPermission.COMPUTE}:
            return ExecutionMode.ULTRA_FAST
        if ToolPermission.NETWORK in permissions or ToolPermission.FILES in permissions:
            return ExecutionMode.BALANCED
        if ToolPermission.BROWSER in permissions or ToolPermission.DESKTOP in permissions:
            return ExecutionMode.COMPUTER_USE
        return ExecutionMode.BALANCED


def create_compiler(available_tools: Dict[str, ToolSpec]) -> LocalCompiler:
    """Factory function."""
    return LocalCompiler(available_tools)