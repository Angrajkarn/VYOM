"""LLM Judge implementations for semantic verification."""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from packages.model_router import ModelRouter, RoutingDecision
from packages.model_router.providers import ProviderRequest
from packages.shared.types import ModelCapability, ExecutionMode


class LLMJudge(ABC):
    """Abstract base for LLM judges."""

    @abstractmethod
    async def judge(self, prompt: str) -> Dict[str, Any]:
        """Evaluate prompt and return judgment."""
        pass


class ModelRouterJudge(LLMJudge):
    """Judge using ModelRouter for structured output."""

    def __init__(self, router: Any, model_name: Optional[str] = None):
        self.router = router
        self.model_name = model_name

    async def judge(self, prompt: str) -> Dict[str, Any]:
        if not self.router:
            return {"passed": True, "confidence": 0.5, "evidence": {}, "issues": ["No judge available"]}

        # Get routing decision for judge task
        routing = await self.router.route(
            task_type="verification",
            required_caps=[ModelCapability.STRUCTURED_OUTPUT, ModelCapability.REASONING],
            mode=ExecutionMode.BALANCED,
            context={"estimated_tokens": 2000},
        )

        # Prepare structured request
        request = ProviderRequest(
            model=routing.model.name,
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": "Evaluate the step and return structured judgment."}
            ],
            temperature=0.0,
            max_tokens=1024,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "verification_judgment",
                    "schema": {
                        "type": "object",
                        "properties": {
                            "passed": {"type": "boolean"},
                            "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                            "evidence": {"type": "object"},
                            "issues": {"type": "array", "items": {"type": "string"}}
                        },
                        "required": ["passed", "confidence", "evidence", "issues"],
                        "additionalProperties": False
                    },
                    "strict": True
                }
            }
        )

        try:
            response = await self.router.call(routing, request)
            result = json.loads(response.content)

            # Validate result structure
            return {
                "passed": bool(result.get("passed", False)),
                "confidence": float(result.get("confidence", 0.5)),
                "evidence": result.get("evidence", {}),
                "issues": result.get("issues", []),
            }
        except Exception as e:
            return {
                "passed": False,
                "confidence": 0.0,
                "evidence": {"error": str(e)},
                "issues": [f"Judge execution failed: {e}"],
            }


class MockJudge(LLMJudge):
    """Mock judge for testing without LLM."""

    def __init__(self, default_pass: bool = True):
        self.default_pass = default_pass

    async def judge(self, prompt: str) -> Dict[str, Any]:
        # Simple heuristic: check for obvious failure indicators
        failure_indicators = ["error", "failed", "timeout", "not found", "exception", "traceback"]
        prompt_lower = prompt.lower()

        passed = self.default_pass
        for indicator in failure_indicators:
            if indicator in prompt_lower:
                passed = False
                break

        return {
            "passed": passed,
            "confidence": 0.8 if passed else 0.6,
            "evidence": {"mock_judge": True},
            "issues": [] if passed else ["Mock judge detected potential failure"],
        }


class CompositeJudge(LLMJudge):
    """Multiple judges with consensus."""

    def __init__(self, judges: list):
        self.judges = judges

    async def judge(self, prompt: str) -> Dict[str, Any]:
        results = []
        for judge in self.judges:
            try:
                result = await judge.judge(prompt)
                results.append(result)
            except Exception:
                continue

        if not results:
            return {"passed": False, "confidence": 0.0, "evidence": {}, "issues": ["All judges failed"]}

        # Consensus: majority vote
        passed_votes = sum(1 for r in results if r.get("passed", False))
        total = len(results)
        passed = passed_votes > total / 2

        avg_confidence = sum(r.get("confidence", 0.5) for r in results) / total

        # Combine issues
        all_issues = []
        for r in results:
            all_issues.extend(r.get("issues", []))

        return {
            "passed": passed,
            "confidence": avg_confidence,
            "evidence": {"individual_results": results},
            "issues": all_issues,
        }


def create_judge(router: Any, judge_type: str = "router") -> LLMJudge:
    """Factory function to create judge."""
    if judge_type == "router":
        return ModelRouterJudge(router)
    elif judge_type == "mock":
        return MockJudge()
    elif judge_type == "composite":
        return CompositeJudge([
            ModelRouterJudge(router),
            MockJudge(),
        ])
    else:
        return MockJudge()