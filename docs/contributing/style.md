# Code Style Guide

Consistent code style for VYOM contributions.

## Python Style

### Ruff Configuration
```toml
# pyproject.toml
[tool.ruff]
line-length = 100
target-version = "py312"
select = [
    "E4",   # Import errors
    "E7",   # Syntax errors
    "E9",   # Runtime errors
    "F",    # Pyflakes
    "I",    # Import sorting
    "UP",   # pyupgrade
    "B",    # Bugbear
    "C4",   # Comprehensions
    "SIM",  # Simplify
    "T10",  # Threading
]
ignore = [
    "E501",  # Line too long (handled by formatter)
    "B008",  # Function calls in default args
]
```

### Type Hints
```python
# Always use type hints
from typing import Dict, List, Optional, Any, Callable, Awaitable

async def process(items: List[str], callback: Callable[[str], Awaitable[str]]) -> Dict[str, str]:
    results: Dict[str, str] = {}
    for item in items:
        results[item] = await callback(item)
    return results

# Use type aliases for complex types
type ToolConfig = Dict[str, Any]
type StepResult = ToolResult
type StepMap = Dict[str, ExecutionStep]
```

### Naming Conventions
```python
# Classes: PascalCase
class ExecutionPlan:
    pass

# Functions/variables: snake_case
def create_execution_plan() -> ExecutionPlan:
    pass

# Constants: UPPER_SNAKE_CASE
MAX_RETRIES = 3
DEFAULT_TIMEOUT = 30

# Private: leading underscore
_internal_cache: Dict[str, Any] = {}

# Type variables: PascalCase with T suffix
T = TypeVar("T")
```

### Docstrings
```python
async def execute_plan(
    self,
    plan: ExecutionPlan,
    tool_executor: ToolExecutor,
    verifier: Optional[Verifier] = None,
) -> ExecutionPlan:
    """Execute a plan with parallel step execution.

    Args:
        plan: The execution plan to run.
        tool_executor: Callable to execute individual tools.
        verifier: Optional verifier for step outputs.

    Returns:
        The completed execution plan with results.

    Raises:
        ExecutionError: If plan execution fails unrecoverably.
    """
    ...
```

### Async Patterns
```python
# Use async/await consistently
async def fetch_data(url: str) -> Dict[str, Any]:
    async with httpx.AsyncClient() as client:
        resp = await client.get(url)
        return resp.json()

# Parallel execution
async def fetch_multiple(urls: List[str]) -> List[Dict[str, Any]]:
    async with httpx.AsyncClient() as client:
        tasks = [client.get(url) for url in urls]
        responses = await asyncio.gather(*tasks)
        return [r.json() for r in responses]

# Semaphore for concurrency control
async def limited_fetch(urls: List[str], limit: int = 5) -> List[Dict]:
    semaphore = asyncio.Semaphore(limit)
    
    async def fetch_one(url: str) -> Dict:
        async with semaphore:
            return await fetch_data(url)
    
    return await asyncio.gather(*[fetch_one(u) for u in urls])
```

### Error Handling
```python
# Custom exceptions
class ExecutionError(Exception):
    def __init__(self, message: str, step_id: Optional[str] = None):
        self.step_id = step_id
        super().__init__(message)

# Use specific exceptions
try:
    result = await risky_operation()
except httpx.TimeoutException:
    raise ExecutionError("Request timeout", step_id="fetch")
except httpx.HTTPStatusError as e:
    if e.response.status_code == 429:
        raise ExecutionError("Rate limited", step_id="api")
    raise

# Context managers for resources
async def with_timeout(coro, timeout: float):
    try:
        return await asyncio.wait_for(coro, timeout=timeout)
    except asyncio.TimeoutError:
        raise ExecutionError(f"Operation timed out after {timeout}s")
```

### Data Classes
```python
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime

@dataclass
class ExecutionStep:
    id: str
    tool: str
    description: str
    input: Dict[str, Any] = field(default_factory=dict)
    depends_on: List[str] = field(default_factory=list)
    status: StepStatus = StepStatus.PENDING
    result: Optional[ToolResult] = None
    retry_count: int = 0
    max_retries: int = 2
    timeout_seconds: int = 30
    requires_approval: bool = False
    parallel_group: Optional[str] = None
```

### Imports Organization
```python
# Standard library
import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# Third party
import httpx
import pydantic
from pydantic import BaseModel, Field

# Local
from packages.shared.types import ExecutionPlan, ExecutionStep
from packages.shared.contracts import ToolManifest
from .exceptions import ExecutionError
```

### Logging
```python
import logging

logger = logging.getLogger(__name__)

# Structured logging
logger.info("Starting plan execution", extra={
    "plan_id": plan.id,
    "step_count": len(plan.steps),
    "mode": plan.mode.value,
})

# Debug with context
logger.debug("Executing step", extra={
    "step_id": step.id,
    "tool": step.tool,
    "attempt": step.retry_count + 1,
})
```

## TypeScript/JavaScript (Frontend)

### ESLint + Prettier
```json
// .eslintrc.json
{
  "extends": [
    "next/core-web-vitals",
    "plugin:@typescript-eslint/recommended",
    "plugin:react-hooks/recommended",
    "prettier"
  ],
  "rules": {
    "@typescript-eslint/no-explicit-any": "warn",
    "@typescript-eslint/no-unused-vars": ["warn", { "argsIgnorePattern": "^_" }],
    "react-hooks/exhaustive-deps": "warn"
  }
}
```

### TypeScript Style
```typescript
// Use interfaces for object shapes
interface ExecutionPlan {
  id: string;
  objective: string;
  steps: ExecutionStep[];
  state: AgentState;
  mode: ExecutionMode;
  createdAt: string;
}

// Type-only imports
import type { ExecutionPlan, ExecutionStep } from '@/types';

// Component props with proper typing
interface TaskComposerProps {
  onPlanCreated: (plan: ExecutionPlan) => void;
  initialGoal?: string;
}

export function TaskComposer({ onPlanCreated, initialGoal }: TaskComposerProps) {
  // ...
}

// Strict typing for hooks
const [plan, setPlan] = useState<ExecutionPlan | null>(null);
const [status, setStatus] = useState<AgentState>('idle');
```

### React Patterns
```typescript
// Custom hooks with proper typing
function useWebSocket(url: string): WebSocket | null {
  const [socket, setSocket] = useState<WebSocket | null>(null);
  
  useEffect(() => {
    const ws = new WebSocket(url);
    ws.onmessage = (e) => handleMessage(JSON.parse(e.data));
    setSocket(ws);
    return () => ws.close();
  }, [url]);
  
  return socket;
}

// Custom hook for async state
function useAsync<T>(promise: Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [loading, setLoading] = useState(true);
  
  useEffect(() => {
    let cancelled = false;
    promise
      .then(d => !cancelled && setData(d))
      .catch(e => !cancelled && setError(e))
      .finally(() => !cancelled && setLoading(false));
    return () => { cancelled = true; };
  }, [promise]);
  
  return { data, error, loading };
}
```

### Component Structure
```tsx
// Component with proper typing
interface ButtonProps {
  variant?: 'primary' | 'secondary' | 'destructive' | 'outline';
  size?: 'sm' | 'md' | 'lg';
  isLoading?: boolean;
  onClick?: () => void;
  children: React.ReactNode;
}

export function Button({ 
  variant = 'primary', 
  size = 'md', 
  isLoading = false, 
  onClick,
  children 
}: ButtonProps) {
  return (
    <button
      className={cn(
        'inline-flex items-center justify-center rounded-lg font-medium transition-colors',
        'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
        'disabled:opacity-50 disabled:pointer-events-none',
        {
          'bg-primary text-primary-foreground hover:bg-primary/90': variant === 'primary',
          'bg-destructive text-destructive-foreground hover:bg-destructive/90': variant === 'destructive',
          'bg-secondary text-secondary-foreground hover:bg-secondary/80': variant === 'secondary',
          'border border-input bg-background hover:bg-accent': variant === 'outline',
          'h-10 px-4 py-2': size === 'md',
          'h-9 px-3 text-sm': size === 'sm',
          'h-12 px-8 text-lg': size === 'lg',
        }
      )}
      disabled={isLoading}
      onClick={onClick}
    >
      {isLoading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
      {children}
    </button>
  );
}
```

### State Management (Zustand)
```typescript
import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface TaskStore {
  currentTask: Task | null;
  currentPlan: ExecutionPlan | null;
  tasks: Task[];
  setCurrentTask: (task: Task | null) => void;
  setCurrentPlan: (plan: ExecutionPlan | null) => void;
  updateStepStatus: (stepId: string, status: StepStatus, result?: ToolResult) => void;
}

export const useTaskStore = create<TaskStore>()(
  persist(
    (set, get) => ({
      currentTask: null,
      currentPlan: null,
      tasks: [],
      setCurrentTask: (task) => set({ currentTask: task }),
      setCurrentPlan: (plan) => set({ currentPlan: plan }),
      updateStepStatus: (stepId, status, result) =>
        set((state) => ({
          currentPlan: state.currentPlan
            ? {
                ...state.currentPlan,
                steps: state.currentPlan.steps.map((step) =>
                  step.id === stepId ? { ...step, status, result } : step
                )
              }
            : null,
        })),
    }),
    { name: 'vyom-task-store' }
  )
);
```

## Git Hooks

```bash
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.5.0
    hooks:
      - id: ruff
        args: [--fix, --exit-non-zero-on-fix]
      - id: ruff-format
  
  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.10.0
    hooks:
      - id: mypy
        additional_dependencies: [pydantic, fastapi, httpx]
  
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.6.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-added-large-files
```

## Code Review Checklist

- [ ] Type hints on all public functions
- [ ] Docstrings for public APIs
- [ ] Error handling with specific exceptions
- [ ] Tests for new functionality
- [ ] No `any` types without justification
- [ ] No `print()` statements (use logging)
- [ ] Async/await used consistently
- [ ] Resources cleaned up (context managers)
- [ ] Tests pass locally
- [ ] Linting passes (`ruff check .`)
- [ ] Type checking passes (`mypy packages/`)
- [ ] Formatting applied (`ruff format .`)