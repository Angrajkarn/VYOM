"""Shared contracts and schemas for VYOM agent platform."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict


class ToolInputSchema(BaseModel):
    """JSON Schema for tool input validation."""
    type: str = "object"
    properties: Dict[str, Any] = Field(default_factory=dict)
    required: List[str] = Field(default_factory=list)
    additionalProperties: bool = False


class ToolOutputSchema(BaseModel):
    """JSON Schema for tool output validation."""
    type: str = "object"
    properties: Dict[str, Any] = Field(default_factory=dict)
    required: List[str] = Field(default_factory=list)


class ToolManifest(BaseModel):
    """Complete tool manifest for registration and discovery."""
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str
    permission: Literal["compute", "browser", "desktop", "files", "network", "terminal", "system"]
    input_schema: ToolInputSchema
    output_schema: ToolOutputSchema
    version: str = "1.0"
    tags: List[str] = Field(default_factory=list)
    requires_approval: bool = False
    timeout_seconds: int = 30
    max_retries: int = 2
    deterministic: bool = False
    examples: List[Dict[str, Any]] = Field(default_factory=list)


class PlannerRequest(BaseModel):
    """Request to the planner."""
    model_config = ConfigDict(extra="forbid")

    objective: str = Field(min_length=1, max_length=2000)
    source: str = Field(default="", max_length=100000)
    available_tools: List[ToolManifest]
    mode: Literal["ultra_fast", "balanced", "deep_reasoning", "research", "computer_use", "fully_local", "cost_optimized"] = "balanced"
    constraints: Dict[str, Any] = Field(default_factory=dict)
    context: Dict[str, Any] = Field(default_factory=dict)


class PlannerResponse(BaseModel):
    """Structured response from planner."""
    model_config = ConfigDict(extra="forbid")

    steps: List[Dict[str, Any]]  # Serialized ExecutionStep
    reasoning: str = ""
    estimated_duration_seconds: int = 0
    warnings: List[str] = Field(default_factory=list)


class ProviderRequest(BaseModel):
    """Unified provider request."""
    model_config = ConfigDict(extra="forbid")

    model: str
    messages: List[Dict[str, str]]
    temperature: float = 0.0
    max_tokens: int = 4096
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[str] = None
    response_format: Optional[Dict[str, Any]] = None
    stream: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ProviderResponse(BaseModel):
    """Unified provider response."""
    model_config = ConfigDict(extra="forbid")

    content: str
    tool_calls: Optional[List[Dict[str, Any]]] = None
    usage: Dict[str, int] = Field(default_factory=dict)
    latency_ms: int = 0
    model: str = ""
    provider: str = ""


class VerificationRequest(BaseModel):
    """Request for verification."""
    model_config = ConfigDict(extra="forbid")

    step: Dict[str, Any]
    result: Dict[str, Any]
    objective: str
    context: Dict[str, Any] = Field(default_factory=dict)


class VerificationResponse(BaseModel):
    """Verification result."""
    model_config = ConfigDict(extra="forbid")

    passed: bool
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: Dict[str, Any] = Field(default_factory=dict)
    issues: List[str] = Field(default_factory=list)
