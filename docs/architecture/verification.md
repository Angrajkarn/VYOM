# Verification Architecture

VYOM's verification system uses a dual-layer approach: deterministic verification for compute tools and LLM-based semantic verification for browser/network/desktop tools.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    DualLayerVerifier                             │
├─────────────────────────────────────────────────────────────────┤
│  ┌────────────────────┐    ┌────────────────────────────────┐  │
│  │ Deterministic      │    │ LLM Judge                        │  │
│  │ Verifier           │    │ (Semantic Verification)         │  │
│  │ - Compute tools    │    │ - Browser actions               │  │
│  │ - Math/transform   │    │ - Network requests              │  │
│  │ - Text processing  │    │ - Desktop automation            │  │
│  └─────────┬───────────┘    └───────────────┬───────────────┘  │
│            │                                 │                  │
│            ▼                                 ▼                  │
│    ┌─────────────────────────────────────────────────────────┐  │
│    │              Combined Result                             │  │
│    │  passed: bool, confidence: float, issues: []            │  │
│    └─────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## Layer 1: Deterministic Verification

For compute tools with exact, verifiable outputs.

```python
class DeterministicVerifier:
    def __init__(self):
        self._verifiers: Dict[str, Callable[[str, str], bool]] = {}
    
    def register(self, tool_name: str, verify_fn: Callable[[str, str], bool]):
        self._verifiers[tool_name] = verify_fn
    
    async def verify(self, step: ExecutionStep, result: ToolResult, 
                     plan_context: Dict) -> VerificationResult:
        tool_name = step.tool
        
        if tool_name not in self._verifiers:
            return VerificationResult(
                passed=True,
                confidence=0.5,
                evidence={"verifier": "none"},
                issues=["No deterministic verifier registered"]
            )
        
        try:
            input_val = self._get_step_input(step, plan_context)
            output_val = result.output or ""
            
            verified = self._verifiers[tool_name](input_val, output_val)
            
            return VerificationResult(
                passed=verified,
                confidence=1.0 if verified else 0.0,
                evidence={"verifier": "deterministic", "tool": tool_name},
                issues=[] if verified else [f"Deterministic verification failed for {tool_name}"]
            )
        except Exception as e:
            return VerificationResult(
                passed=False,
                confidence=0.0,
                evidence={"error": str(e)},
                issues=[f"Verification error: {e}"]
            )
```

### Built-in Verifiers

```python
def _verify_count(input_val: str, output_val: str) -> bool:
    try:
        import json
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

def _verify_checksum(input_val: str, output_val: str) -> bool:
    try:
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
```

## Layer 2: LLM Judge Verification

For browser, network, and desktop tools where deterministic verification isn't possible.

```python
class LLMJudgeVerifier:
    def __init__(self, model_router: ModelRouter):
        self.model_router = model_router
    
    async def verify(self, step: ExecutionStep, result: ToolResult, 
                     plan_context: Dict) -> VerificationResult:
        if result.status != StepStatus.COMPLETED:
            return VerificationResult(
                passed=False,
                confidence=0.0,
                evidence={"verifier": "llm_judge"},
                issues=["Step did not complete successfully"]
            )
        
        prompt = self._build_judge_prompt(
            objective=plan_context.get("objective", ""),
            step_description=step.description,
            input_data=self._get_step_input(step, plan_context),
            output_data=result.output or ""
        )
        
        try:
            # Route to appropriate model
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
                }
            )
            
            response = await self.model_router.call(routing, request)
            result = json.loads(response.content)
            
            return VerificationResult(
                passed=result.get("passed", False),
                confidence=result.get("confidence", 0.5),
                evidence=result.get("evidence", {}),
                issues=result.get("issues", [])
            )
        except Exception as e:
            return VerificationResult(
                passed=False,
                confidence=0.0,
                evidence={"verifier": "llm_judge", "error": str(e)},
                issues=[f"Judge error: {e}"]
            )
    
    def _build_judge_prompt(self, objective: str, step_desc: str, 
                           input_val: str, output_val: str) -> str:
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
- Are there obvious errors or hallucinations?
- For extractions: is the extracted data accurate?
- For actions: did the action likely succeed?
"""
```

## Combined Verification

```python
class DualLayerVerifier:
    def __init__(self, deterministic: DeterministicVerifier, 
                 llm_judge: Optional[LLMJudgeVerifier] = None):
        self.deterministic = deterministic
        self.llm_judge = llm_judge
    
    async def verify(self, step: ExecutionStep, result: ToolResult, 
                     plan_context: Dict) -> VerificationResult:
        # Layer 1: Deterministic (fast, 100% reliable)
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

## Verification Result

```python
@dataclass
class VerificationResult:
    passed: bool
    confidence: float  # 0.0 - 1.0
    evidence: Dict[str, Any]
    issues: List[str]
```

## Integration with Executor

```python
async def _execute_step(self, step, plan, tool_executor, verifier, recovery, callback):
    # Execute tool
    result = await tool_executor(step, plan)
    step.result = result
    
    # Verify if enabled
    if self.config.enable_verification and verifier and result.status == StepStatus.COMPLETED:
        verified = await verifier.verify(step, result, plan)
        
        if not verified.passed:
            result.status = StepStatus.FAILED
            result.error = f"Verification failed: {verified.issues}"
            
            if step.retry_count < step.max_retries:
                step.retry_count += 1
                await asyncio.sleep(0.5 * (2 ** step.retry_count))
                return await self._execute_step(step, plan, tool_executor, verifier, recovery, callback)
            
            return
        
        step.status = StepStatus.COMPLETED
    
    if callback:
        await callback(plan)
```

## Configuration

```python
@dataclass
class VerificationConfig:
    enable_deterministic: bool = True
    enable_llm_judge: bool = True
    judge_threshold: float = 0.7  # Minimum confidence for LLM judge
    judge_model: str = "balanced"  # Model selection for judge
```

## Best Practices

1. **Always verify** - Never trust tool output without verification
2. **Use deterministic first** - Fast, 100% reliable for compute tools
3. **LLM judge for semantic tools** - Browser, network, desktop
3. **Set appropriate thresholds** - Balance false positives/negatives
4. **Log verification results** - For debugging and audit
4. **Handle verification failures** - Trigger recovery or escalation