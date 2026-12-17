"""Core type definitions for VYOM agent platform."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field, ConfigDict


class StepStatus(str, Enum):
    """Execution step status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"
    SKIPPED = "skipped"
    REQUIRES_APPROVAL = "requires_approval"


class AgentState(str, Enum):
    """Overall agent execution state."""
    IDLE = "idle"
    PLANNING = "planning"
    EXECUTING = "executing"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    REQUIRES_APPROVAL = "requires_approval"


class ToolPermission(str, Enum):
    """Tool permission levels."""
    COMPUTE = "compute"        # Pure computation, no side effects
    BROWSER = "browser"        # Browser automation
    DESKTOP = "desktop"        # Desktop/computer use
    FILES = "files"            # File system operations
    NETWORK = "network"        # Network/API calls
    TERMINAL = "terminal"      # Terminal/command execution
    SYSTEM = "system"          # System-level operations


class ModelCapability(str, Enum):
    """Model capabilities."""
    TEXT = "text"
    VISION = "vision"
    TOOL_CALLING = "tool_calling"
    STRUCTURED_OUTPUT = "structured_output"
    REASONING = "reasoning"
    CODE = "code"


class ExecutionMode(str, Enum):
    """Execution modes for different task types."""
    ULTRA_FAST = "ultra_fast"      # Deterministic only, no LLM
    BALANCED = "balanced"          # Default: deterministic + LLM for planning
    DEEP_REASONING = "deep_reasoning"  # Extended reasoning, more LLM calls
    RESEARCH = "research"          # Multi-source research, citations
    COMPUTER_USE = "computer_use"  # Desktop/browser automation
    FULLY_LOCAL = "fully_local"    # Only local models
    COST_OPTIMIZED = "cost_optimized"  # Minimize API costs


@dataclass
class ToolSpec:
    """Tool specification for registration and discovery."""
    name: str
    description: str
    permission: ToolPermission
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    version: str = "1.0"
    tags: List[str] = field(default_factory=list)
    requires_approval: bool = False
    timeout_seconds: int = 30
    retries: int = 2
    deterministic: bool = False  # If True, skip LLM verification


@dataclass
class ToolResult:
    """Result of tool execution."""
    tool: str
    status: StepStatus
    output: Any = None
    error: Optional[str] = None
    verification: Optional[Dict[str, Any]] = None
    duration_ms: float = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


class ExecutionStep(BaseModel):
    """Single step in an execution plan."""
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    tool: str
    description: str
    input: Dict[str, Any] = Field(default_factory=dict)
    depends_on: List[str] = Field(default_factory=list)  # Step IDs
    status: StepStatus = StepStatus.PENDING
    result: Optional[ToolResult] = None
    retry_count: int = 0
    max_retries: int = 2
    timeout_seconds: int = 30
    requires_approval: bool = False
    parallel_group: Optional[str] = None  # For parallel execution


class ExecutionPlan(BaseModel):
    """Complete execution plan (DAG of steps)."""
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    objective: str
    steps: List[ExecutionStep] = Field(default_factory=list)
    state: AgentState = AgentState.IDLE
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    mode: ExecutionMode = ExecutionMode.BALANCED
    priority: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)
    context: Dict[str, Any] = Field(default_factory=dict)  # Runtime context

    def get_ready_steps(self) -> List[ExecutionStep]:
        """Get steps that are ready to execute (dependencies met)."""
        completed_ids = {s.id for s in self.steps if s.status == StepStatus.COMPLETED}
        ready = []
        for step in self.steps:
            if step.status != StepStatus.PENDING:
                continue
            if all(dep in completed_ids for dep in step.depends_on):
                ready.append(step)
        return ready

    def get_parallel_groups(self) -> Dict[str, List[ExecutionStep]]:
        """Group ready steps by parallel_group for concurrent execution."""
        ready = self.get_ready_steps()
        groups: Dict[str, List[ExecutionStep]] = {}
        for step in ready:
            key = step.parallel_group or f"single_{step.id}"
            groups.setdefault(key, []).append(step)
        return groups

    def has_pending_steps(self) -> bool:
        """Check if plan has any pending steps."""
        return any(s.status == StepStatus.PENDING for s in self.steps)

    def has_failed_steps(self) -> bool:
        """Check if plan has any failed steps."""
        return any(s.status == StepStatus.FAILED for s in self.steps)


@dataclass
class ModelConfig:
    """Model configuration."""
    name: str
    provider: str
    capabilities: List[ModelCapability]
    max_tokens: int = 4096
    temperature: float = 0.0
    timeout_seconds: int = 60
    cost_per_1k_input: float = 0.0
    cost_per_1k_output: float = 0.0
    context_window: int = 128000
    supports_streaming: bool = True
    supports_parallel_tool_calls: bool = True


@dataclass
class ProviderConfig:
    """Provider configuration."""
    name: str
    type: str  # openai, anthropic, ollama, vllm, gemini, etc.
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    models: List[ModelConfig] = field(default_factory=list)
    headers: Dict[str, str] = field(default_factory=dict)
    rate_limit_rpm: int = 60
    rate_limit_tpm: int = 100000


@dataclass
class MemoryEntry:
    """Memory entry for storage and retrieval."""
    type: str  # working, episodic, semantic, procedural, preference
    content: Any
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    accessed_at: datetime = field(default_factory=datetime.utcnow)
    access_count: int = 0
    expires_at: Optional[datetime] = None
    tags: List[str] = field(default_factory=list)


@dataclass
class WorkflowDefinition:
    """Serializable workflow definition."""
    name: str
    description: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    version: str = "1.0"
    trigger: Dict[str, Any] = field(default_factory=dict)  # schedule, webhook, event, manual
    steps: List[Dict[str, Any]] = field(default_factory=list)  # Serialized ExecutionStep
    variables: Dict[str, Any] = field(default_factory=dict)
    error_handlers: List[Dict[str, Any]] = field(default_factory=list)
    notifications: List[Dict[str, Any]] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    tags: List[str] = field(default_factory=list)


@dataclass
class SecurityPolicy:
    """Security policy for tool execution."""
    tool_permissions: Dict[str, ToolPermission] = field(default_factory=dict)
    require_approval_for: List[str] = field(default_factory=list)
    network_allowlist: List[str] = field(default_factory=list)
    network_denylist: List[str] = field(default_factory=list)
    filesystem_roots: List[str] = field(default_factory=list)
    max_execution_time_seconds: int = 3600
    max_memory_mb: int = 1024
    max_concurrent_tasks: int = 10
    enable_prompt_injection_detection: bool = True
    enable_audit_logging: bool = True
    redact_secrets: bool = True
