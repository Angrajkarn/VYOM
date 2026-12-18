# Verification API Reference

Complete reference for VYOM's dual-layer verification system.

## DualLayerVerifier

Main verification orchestrator combining deterministic and LLM-based verification.

```python
from packages.verification import DualLayerVerifier, create_default_verifier
from packages.shared.types import ToolPermission, StepStatus

verifier = create_default_verifier(model_router)
# or
det = DeterministicVerifier()
det.register("count", _verify_count)
llm_judge = LLMJudgeVerifier(model_router)
verifier = DualLayerVerifier(deterministic=det, llm_judge=llm_judge)
```

## VerificationResult

```python
@dataclass
class VerificationResult:
    passed: bool
    confidence: float  # 0.0 - 1.0
    evidence: Dict[str, Any]
    issues: List[str]
```

## DeterministicVerifier

Fast, 100% reliable verification for compute tools.

```python
class DeterministicVerifier:
    def __init__(self):
        self._verifiers: Dict[str, Callable[[str, str], bool]] = {}
    
    def register(self, tool_name: str, verify_fn: Callable[[str, str], bool]):
        """Register a verification function for a tool."""
    
    async def verify(self, step: ExecutionStep, result: ToolResult, 
                     plan_context: Dict) -> VerificationResult:
        """Verify step result using registered deterministic function."""
```

### Registering Verifiers

```python
verifier = DeterministicVerifier()
verifier.register("count", _verify_count)
verifier.register("deduplicate", _verify_deduplicate)
verifier.register("sort", _verify_sort)
verifier.register("keywords", _verify_keywords)
verifier.register("checksum", _verify_checksum)
verifier.register("links", _verify_links)
verifier.register("headings", _verify_headings)
verifier.register("html", _verify_html)
verifier.register("snapshot", _verify_snapshot)
```

### Built-in Verifiers

```python
def _verify_count(input_val: str, output_val: str) -> bool:
    try:
        import json, re
        expected = {
            "words": len(re.findall(r"\w+(?:[''-]\w+)*", input_val.casefold())),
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
            return re.findall(r"\w+(?:[''-]\w+)*", s.casefold())
        expected = Counter(words(input_val)).most_common(10)
        actual = json.loads(output_val)
        return actual == [[k, v] for k, v in expected]
    except Exception:
        return False

def _verify_checksum(input_val: str, output_val: str) -> bool:
    try:
        import hashlib
        expected = hashlib.sha256(input_val.encode()).hexdigest()
        return output_val == expected
    except Exception:
        return False

def _verify_links(input_val: str, output_val: str) -> bool:
    import re
    expected = list(dict.fromkeys(re.findall(r'https?://[^\s<>"]+', input_val)))
    actual = output_val.splitlines()
    return actual == expected

def _verify_headings(input_val: str, output_val: str) -> bool:
    import re
    expected = [
        line.lstrip("# ").strip()
        for line in input_val.splitlines()
        if re.match(r"^#{1,6}\s+\S", line)
    ]
    actual = output_val.splitlines()
    return actual == expected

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
        import json, base64
        record = json.loads(output_val)
        image = base64.b64decode(record["png"], validate=True)
        return (
            image.startswith(b"\x89PNG\r\n\x1a\n")
            and image.endswith(b"IEND\xaeB`\x82")
            and bool(record["accessibility"])
            and record["source_sha256"] == hashlib.sha256(input_val.encode()).hexdigest()
        )
    except Exception:
        return False
```

## LLMJudgeVerifier

Semantic verification for browser, network, and desktop tools.

```python
class LLMJudgeVerifier:
    def __init__(self, model_router):
        self.model_router = model_router
    
    async def verify(self, step, result, plan_context) -> VerificationResult:
        if result.status != StepStatus.COMPLETED:
            return VerificationResult(False, 0.0, {}, ["Step did not complete"])
        
        prompt = self._build_judge_prompt(
            objective=plan_context.get("objective", ""),
            step_description=step.description,
            input_data=self._get_step_input(step, plan_context),
            output_data=result.output or ""
        )
        
        # Use model router with structured output
        routing = await self.model_router.route(
            task_type="verification",
            required_caps=[ModelCapability.STRUCTURED_OUTPUT, ModelCapability.REASONING],
            mode=ExecutionMode.BALANCED,
            context={"estimated_tokens": 2000}
        )
        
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
                    }
                }
            )
        
        response = await self.model_router.call(routing, request)
        return self._parse_judgment(response.content)
```

## DualLayerVerifier

Combines deterministic and LLM verification.

```python
class DualLayerVerifier:
    def __init__(self, deterministic: DeterministicVerifier, 
                 llm_judge: Optional[LLMJudgeVerifier] = None):
        self.deterministic = deterministic
        self.llm_judge = llm_judge
    
    async def verify(self, step, result, plan_context) -> VerificationResult:
        # Layer 1: Deterministic
        det_result = await self.deterministic.verify(step, result, plan_context)
        
        if not det_result.passed:
            return det_result
        
        # Layer 2: LLM judge for semantic tools
        if self.llm_judge and step.permission in (
            ToolPermission.BROWSER, ToolPermission.NETWORK, ToolPermission.DESKTOP
        ):
            llm_result = await self.llm_judge.verify(step, result, plan_context)
            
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
```

## Factory Functions

```python
def create_default_verifier(model_router=None) -> DualLayerVerifier:
    """Create verifier with built-in deterministic checks."""
    det = DeterministicVerifier()
    # Register built-in verifiers
    det.register("count", _verify_count)
    det.register("deduplicate", _verify_dedup)
    det.register("sort", _verify_sort)
    det.register("keywords", _verify_keywords)
    det.register("checksum", _verify_checksum)
    det.register("links", _verify_links)
    det.register("headings", _verify_headings)
    det.register("html", _verify_html)
    det.register("snapshot", _verify_snapshot)
    
    llm_judge = None
    if model_router:
        from packages.verification.judges import create_judge
        llm_judge = create_judge(model_router)
    
    return DualLayerVerifier(det, llm_judge)
```

## Usage in AgentCore

```python
# In AgentCore.execute_plan()
if self.config.enable_verification and verifier and result.status == StepStatus.COMPLETED:
    verified = await verifier.verify(step, result, plan)
    
    if not verified.passed:
        result.status = StepStatus.FAILED
        result.error = f"Verification failed: {verified.issues}"
        
        if attempt < step.max_retries:
            continue  # Retry
        
        return
    
    step.status = StepStatus.COMPLETED
```

## VerificationResult Details

```python
@dataclass
class VerificationResult:
    passed: bool
    confidence: float  # 0.0 - 1.0
    evidence: Dict[str, Any]
    issues: List[str]
```

## Integration with Recovery

```python
# In AgentCore.execute_plan()
if recovery and plan.has_failed_steps():
    await recovery.recover(plan, tool_executor, verifier)
```

## Custom Verifiers

```python
def my_custom_verifier(input_val: str, output_val: str) -> bool:
    # Custom logic
    return True

verifier = create_default_verifier(model_router)
verifier.deterministic.register("my_tool", my_custom_verifier)
```

## Verification Prompt Template

```python
JUDGE_PROMPT = """You are a verification judge for an autonomous agent.

OBJECTIVE: {objective}
STEP: {step_desc}
INPUT: {input_val[:1000]}
OUTPUT: {output_val[:2000]}

Determine if this step successfully achieved its intended purpose.

Return ONLY valid JSON:
{
  "passed": true/false,
  "confidence": 0.0-1.0,
  "evidence": {},
  "issues": ["list of issues if any"]
}

Criteria:
- Did the action produce the expected type of result?
- Is the output relevant to the step description?
- Are there obvious errors or hallucinations?
- For extractions: is the extracted data accurate?
- For actions: did the action likely succeed?
"""
```

## Mock Judge for Testing

```python
class MockJudge(LLMJudge):
    def __init__(self, default_pass=True):
        self.default_pass = default_pass
    
    async def judge(self, prompt: str) -> Dict:
        failure_indicators = ["error", "failed", "timeout", "not found", "exception"]
        prompt_lower = prompt.lower()
        passed = self.default_pass and not any(ind in prompt_lower for ind in failure_indicators)
        
        return {
            "passed": passed,
            "confidence": 0.8 if passed else 0.6,
            "evidence": {"mock_judge": True},
            "issues": [] if passed else ["Mock judge detected potential failure"]
        }
```