"""Dual-layer verifier: deterministic checks + LLM judge for semantic verification."""

from __future__ import annotations

import json
import re
import hashlib
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Callable
from abc import ABC, abstractmethod

from packages.shared.types import ExecutionStep, ToolResult, ToolPermission, StepStatus
from packages.shared.contracts import VerificationRequest, VerificationResponse


@dataclass
class VerificationResult:
    """Result of verification."""
    passed: bool
    confidence: float  # 0.0 - 1.0
    evidence: Dict[str, Any]
    issues: List[str]


class BaseVerifier(ABC):
    """Abstract base for verifiers."""

    @abstractmethod
    async def verify(self, step: ExecutionStep, result: ToolResult, plan_context: Dict) -> VerificationResult:
        pass


class DeterministicVerifier(BaseVerifier):
    """Deterministic verification for compute tools."""

    def __init__(self):
        self._verifiers: Dict[str, Callable] = {}

    def register(self, tool_name: str, verify_fn: Callable[[str, str], bool]):
        """Register a verification function for a tool."""
        self._verifiers[tool_name] = verify_fn

    async def verify(self, step: ExecutionStep, result: ToolResult, plan_context: Dict) -> VerificationResult:
        tool_name = step.tool

        if tool_name not in self._verifiers:
            return VerificationResult(
                passed=True,  # Unknown tool - assume pass
                confidence=0.5,
                evidence={"verifier": "none"},
                issues=["No deterministic verifier registered"],
            )

        try:
            # Get input value
            input_value = self._get_step_input(step, plan_context)
            output_value = result.output or ""

            verified = self._verifiers[tool_name](input_value, output_value)

            return VerificationResult(
                passed=verified,
                confidence=1.0 if verified else 0.0,
                evidence={"verifier": "deterministic", "tool": tool_name},
                issues=[] if verified else [f"Deterministic verification failed for {tool_name}"],
            )
        except Exception as e:
            return VerificationResult(
                passed=False,
                confidence=0.0,
                evidence={"verifier": "deterministic", "error": str(e)},
                issues=[f"Verification error: {e}"],
            )

    def _get_step_input(self, step: ExecutionStep, plan_context: Dict) -> str:
        """Get input value for step."""
        # This would be filled by the executor with actual input
        return step.input.get("value", "") if isinstance(step.input, dict) else str(step.input)


class LLMJudgeVerifier(BaseVerifier):
    """LLM-based semantic verification for browser/network/desktop tools."""

    def __init__(self, judge: Any):
        self.judge = judge

    async def verify(self, step: ExecutionStep, result: ToolResult, plan_context: Dict) -> VerificationResult:
        if result.status != StepStatus.COMPLETED:
            return VerificationResult(
                passed=False,
                confidence=0.0,
                evidence={"verifier": "llm_judge"},
                issues=["Step did not complete successfully"],
            )

        # Prepare context for judge
        objective = plan_context.get("objective", "")
        step_desc = step.description
        input_val = self._get_step_input(step, plan_context)
        output_val = result.output or ""

        # Build judge prompt
        prompt = self._build_judge_prompt(objective, step_desc, input_val, output_val)

        try:
            # Call judge
            judge_result = await self.judge.judge(prompt)

            passed = judge_result.get("passed", False)
            confidence = judge_result.get("confidence", 0.5)
            evidence = judge_result.get("evidence", {})
            issues = judge_result.get("issues", [])

            return VerificationResult(
                passed=passed,
                confidence=confidence,
                evidence={"verifier": "llm_judge", **evidence},
                issues=issues,
            )
        except Exception as e:
            return VerificationResult(
                passed=False,
                confidence=0.0,
                evidence={"verifier": "llm_judge", "error": str(e)},
                issues=[f"Judge error: {e}"],
            )

    def _build_judge_prompt(self, objective: str, step_desc: str, input_val: str, output_val: str) -> str:
        return f"""You are a verification judge for an autonomous agent.

OBJECTIVE: {objective}
STEP: {step_desc}
INPUT: {input_val[:1000]}
OUTPUT: {output_val[:2000]}

Determine if this step successfully achieved its intended purpose.

Return ONLY valid JSON:
{{
  "passed": true/false,
  "confidence": 0.0-1.0,
  "evidence": {{}},
  "issues": ["list of issues if any"]
}}

Criteria:
- Did the action produce the expected type of result?
- Is the output relevant to the step description?
- Are there obvious errors or failures?
- For extractions: is the extracted data valid?
- For clicks/types: did the action likely succeed?
"""

    def _get_step_input(self, step: ExecutionStep, plan_context: Dict) -> str:
        return step.input.get("value", "") if isinstance(step.input, dict) else str(step.input)


class DualLayerVerifier:
    """Combines deterministic + LLM verification."""

    def __init__(self, deterministic: DeterministicVerifier, llm_judge: Optional[LLMJudgeVerifier] = None):
        self.deterministic = deterministic
        self.llm_judge = llm_judge

    async def verify(self, step: ExecutionStep, result: ToolResult, plan_context: Dict) -> VerificationResult:
        # Layer 1: Deterministic verification (fast, 100% reliable)
        det_result = await self.deterministic.verify(step, result, plan_context)

        if not det_result.passed:
            return det_result

        # Layer 2: LLM judge for semantic tools (browser, network, desktop)
        if self.llm_judge and step.tool_permission in (ToolPermission.BROWSER, ToolPermission.NETWORK, ToolPermission.DESKTOP):
            llm_result = await self.llm_judge.verify(step, result, plan_context)
            # Combine: both must pass
            return VerificationResult(
                passed=llm_result.passed,
                confidence=min(det_result.confidence, llm_result.confidence),
                evidence={
                    "deterministic": det_result.evidence,
                    "llm_judge": llm_result.evidence,
                },
                issues=det_result.issues + llm_result.issues,
            )

        return det_result

    def register_deterministic(self, tool_name: str, verify_fn: Callable[[str, str], bool]):
        """Register deterministic verifier for a tool."""
        self.deterministic.register(tool_name, verify_fn)


def create_default_verifier(model_router: Optional[Any] = None) -> DualLayerVerifier:
    """Create verifier with built-in deterministic checks."""
    det = DeterministicVerifier()

    # Register built-in verifiers
    det.register("count", _verify_count)
    det.register("deduplicate", _verify_deduplicate)
    det.register("sort", _verify_sort)
    det.register("keywords", _verify_keywords)
    det.register("checksum", _verify_checksum)
    det.register("links", _verify_links)
    det.register("headings", _verify_headings)
    det.register("html", _verify_html)
    det.register("snapshot", _verify_snapshot)

    llm_judge = None
    if model_router:
        from .judges import create_judge
        judge = create_judge(model_router)
        llm_judge = LLMJudgeVerifier(judge)

    return DualLayerVerifier(det, llm_judge)


# Built-in deterministic verifiers
def _verify_count(input_val: str, output_val: str) -> bool:
    try:
        import json
        expected = {
            "words": len(re.findall(r"\w+(?:['’-]\w+)*", input_val.casefold())),
            "lines": len(input_val.splitlines()),
            "characters": len(input_val),
        }
        actual = json.loads(output_val)
        return actual == expected
    except Exception:
        return False


def _verify_deduplicate(input_val: str, output_val: str) -> bool:
    try:
        expected = "\n".join(dict.fromkeys(input_val.splitlines()))
        return output_val == expected
    except Exception:
        return False


def _verify_sort(input_val: str, output_val: str) -> bool:
    try:
        expected = "\n".join(sorted(input_val.splitlines()))
        return output_val == expected
    except Exception:
        return False


def _verify_keywords(input_val: str, output_val: str) -> bool:
    try:
        import json
        from collections import Counter
        import re

        def words(s):
            return re.findall(r"\w+(?:['’-]\w+)*", s.casefold())

        expected = Counter(words(input_val)).most_common(10)
        actual = json.loads(output_val)
        return actual == [[k, v] for k, v in expected]
    except Exception:
        return False


def _verify_checksum(input_val: str, output_val: str) -> bool:
    try:
        expected = hashlib.sha256(input_val.encode()).hexdigest()
        return output_val == expected
    except Exception:
        return False


def _verify_links(input_val: str, output_val: str) -> bool:
    try:
        import re
        expected = list(dict.fromkeys(re.findall(r'https?://[^\s<>"’]+', input_val)))
        actual = output_val.splitlines()
        return actual == expected
    except Exception:
        return False


def _verify_headings(input_val: str, output_val: str) -> bool:
    try:
        import re
        expected = [
            line.lstrip("# ").strip()
            for line in input_val.splitlines()
            if re.match(r"^#{1,6}\s+\S", line)
        ]
        actual = output_val.splitlines()
        return actual == expected
    except Exception:
        return False


def _verify_html(input_val: str, output_val: str) -> bool:
    try:
        import json
        from html.parser import HTMLParser

        class Titles(HTMLParser):
            def __init__(self):
                super().__init__()
                self.values = []
                self.tag = None

            def handle_starttag(self, tag, attrs):
                if tag in ("h1", "h2", "h3"):
                    self.tag = tag
                    self.values.append("")

            def handle_data(self, text):
                if self.tag:
                    self.values[-1] += text

            def handle_endtag(self, tag):
                if tag == self.tag:
                    self.tag = None

        parser = Titles()
        parser.feed(input_val)
        expected = [" ".join(v.split()) for v in parser.values]
        actual = json.loads(output_val)
        return actual == expected
    except Exception:
        return False


def _verify_snapshot(input_val: str, output_val: str) -> bool:
    try:
        import json
        import base64

        record = json.loads(output_val)
        image = base64.b64decode(record["png"], validate=True)
        return (
            image.startswith(b"\x89PNG\r\n\x1a\n")
            and image.endswith(b"IEND\xaeB`\x82")
            and bool(record.get("accessibility"))
            and record["source_sha256"] == hashlib.sha256(input_val.encode()).hexdigest()
        )
    except Exception:
        return False