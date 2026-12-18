# Creating Tools

Guide to developing custom tools for VYOM.

## Overview

Tools are atomic operations that the agent can execute. Each tool:
- Has a single, well-defined purpose
- Declares input/output schemas
- Declares permissions needed
- Can be deterministic or non-deterministic
- Runs in a sandbox

## Tool Structure

```python
from packages.plugin_sdk.base import BaseTool, ToolResult, ToolSpec, Permission
from typing import Dict, Any, List

class MyTool(BaseTool):
    @property
    def name(self) -> str:
        return "my_tool"  # Unique identifier
    
    @property
    def description(self) -> str:
        return "What this tool does"
    
    @property
    def permission(self) -> Permission:
        return Permission.COMPUTE  # or NETWORK, FILES, DESKTOP, TERMINAL, SYSTEM
    
    @property
    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "param1": {"type": "string", "description": "Description"},
                "param2": {"type": "integer", "minimum": 0, "default": 10}
            },
            "required": ["param1"]
        }
    
    @property
    def output_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "result": {"type": "string"},
                "metadata": {"type": "object"}
            }
        }
    
    @property
    def version(self) -> str:
        return "1.0.0"
    
    @property
    def tags(self) -> List[str]:
        return ["category", "subcategory"]
    
    @property
    def requires_approval(self) -> bool:
        return self.permission in (Permission.NETWORK, Permission.FILES, Permission.DESKTOP)
    
    @property
    def timeout_seconds(self) -> int:
        return 30
    
    @property
    def max_retries(self) -> int:
        return 2
    
    @property
    def deterministic(self) -> bool:
        return False  # True for pure functions
    
    async def initialize(self):
        """Initialize resources (HTTP clients, connections, etc.)"""
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def shutdown(self):
        """Cleanup resources"""
        await self.client.aclose()
    
    async def execute(self, input_data: Dict[str, Any]) -> ToolResult:
        """Execute the tool with input data."""
        try:
            # Validate input
            param1 = input_data["param1"]
            param2 = input_data.get("param2", 10)
            
            # Do work
            result = await self._do_work(param1, param2)
            
            return ToolResult(
                success=True,
                output={"result": result, "meta": {"processed": True}},
                duration_ms=0,  # Set by sandbox
                metadata={"source": "my_tool"}
            )
        except Exception as e:
            return ToolResult(
                success=False,
                error=str(e),
                metadata={"error_type": type(e).__name__}
            )
    
    async def verify(self, input_data: Dict[str, Any], output: Any) -> bool:
        """Optional: Verify output correctness"""
        return True
```

## Permissions

| Permission | Description | Requires Approval |
|------------|-------------|-------------------|
| `COMPUTE` | Pure computation, no side effects | No |
| `NETWORK` | HTTP requests, API calls | Yes |
| `FILES` | Read/write files | Yes |
| `DESKTOP` | Mouse/keyboard/screen | Yes |
| `TERMINAL` | Shell commands | Yes |
| `SYSTEM` | System-level operations | Yes |

## Input/Output Schemas

Use JSON Schema (Draft 7) for validation:

```python
@property
def input_schema(self) -> Dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "format": "uri",
                "description": "URL to fetch"
            },
            "selector": {
                "type": "string",
                "default": "body",
                "description": "CSS selector"
            },
            "timeout": {
                "type": "integer",
                "minimum": 1,
                "maximum": 120,
                "default": 30
            }
        },
        "required": ["url"],
        "additionalProperties": False
    }

@property
def output_schema(self) -> Dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "content": {"type": "string"},
            "links": {"type": "array", "items": {"type": "string"}}
        },
        "required": ["title", "content"]
    }
```

## ToolResult

```python
from packages.plugin_sdk.base import ToolResult, StepStatus

# Success
return ToolResult(
    success=True,
    output={"result": "data"},
    duration_ms=150,
    metadata={"source": "my_tool"}
)

# Failure
return ToolResult(
    success=False,
    error="Connection timeout",
    duration_ms=5000,
    metadata={"error_type": "TimeoutError"}
)
```

## Verification

Override `verify()` for custom validation:

```python
async def verify(self, input_data: Dict[str, Any], output: Any) -> bool:
    if not output.get("success"):
        return False
    if "required_field" not in output.get("output", {}):
        return False
    return True
```

## Resource Management

```python
async def initialize(self):
    """Called once when tool is created"""
    self.session = aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=self.timeout_seconds)
    )
    # Initialize connections, load models, etc.

async def shutdown(self):
    """Cleanup resources"""
    if hasattr(self, 'session'):
        await self.session.close()
    # Close connections, save state, etc.
```

## Configuration

```python
def __init__(self, config: Optional[Dict[str, Any]] = None):
    self.config = config or {}
    self.timeout = self.config.get("timeout", 30)
    self.max_retries = self.config.get("max_retries", 2)
```

## Tool Manifest

In your plugin's `manifest.json`:

```json
{
  "tools": [
    {
      "name": "fetch_webpage",
      "description": "Fetch and parse webpage content",
      "permission": "network",
      "input_schema": {
        "type": "object",
        "properties": {
          "url": {"type": "string", "format": "uri"},
          "selector": {"type": "string", "default": "body"}
        },
        "required": ["url"]
      },
      "output_schema": {
        "type": "object",
        "properties": {
          "title": {"type": "string"},
          "content": {"type": "string"},
          "links": {"type": "array", "items": {"type": "string"}}
        }
      },
      "version": "1.0",
      "tags": ["web", "scraping"],
      "requires_approval": true,
      "timeout_seconds": 30,
      "max_retries": 2,
      "deterministic": false,
      "examples": [
        {"input": {"url": "https://example.com"}, "output": {"title": "Example", "content": "..."}}
      ]
    }
  ]
}
```

## Testing

```python
import pytest
from my_plugin.tools import MyTool

@pytest.fixture
async def tool():
    tool = MyTool()
    await tool.initialize()
    yield tool
    await tool.shutdown()

@pytest.mark.asyncio
async def test_basic_execution(tool):
    result = await tool.execute({"url": "https://example.com"})
    assert result.success
    assert "title" in result.output
    assert result.output["title"] == "Example Domain"

@pytest.mark.asyncio
async def test_error_handling(tool):
    result = await tool.execute({"url": "https://invalid.invalid"})
    assert not result.success
    assert "error" in result.metadata
```

## Best Practices

1. **Single responsibility** - One tool, one purpose
2. **Validate early** - Use JSON Schema validation
3. **Handle errors gracefully** - Return ToolResult with error
3. **Use timeouts** - Prevent hanging
3. **Clean up resources** - Implement shutdown()
3. **Log appropriately** - Use structured logging
3. **Make it testable** - Pure functions where possible
3. **Document with examples** - Include in manifest
3. **Version properly** - Semantic versioning
3. **Handle retries** - Use max_retries for transient failures
3. **Respect timeouts** - Don't block indefinitely

## Packaging

```
my-tool/
├── manifest.json
├── pyproject.toml
├── src/
│   └── my_tool/
│       ├── __init__.py
│       └── tool.py
├── tests/
│   └── test_tool.py
└── README.md
```

## Common Patterns

### HTTP Client Tool
```python
class HTTPTool(BaseTool):
    async def initialize(self):
        self.client = httpx.AsyncClient(timeout=self.timeout)
    
    async def execute(self, input_data):
        response = await self.client.request(
            method=input_data.get("method", "GET"),
            url=input_data["url"],
            headers=input_data.get("headers"),
            json=input_data.get("json"),
            params=input_data.get("params"),
        )
        return ToolResult(success=True, output=response.json())
```

### File Processing Tool
```python
class FileProcessorTool(BaseTool):
    @property
    def permission(self) -> Permission:
        return Permission.FILES
    
    async def execute(self, input_data):
        path = Path(input_data["path"])
        operation = input_data["operation"]
        
        if operation == "read":
            content = path.read_text()
        elif operation == "write":
            path.write_text(input_data["content"])
        elif operation == "append":
            with path.open("a") as f:
                f.write(input_data["content"])
        
        return ToolResult(success=True, output={"path": str(path)})
```

### Data Transformation Tool
```python
class TransformTool(BaseTool):
    @property
    def permission(self) -> Permission:
        return Permission.COMPUTE
    
    @property
    def deterministic(self) -> bool:
        return True
    
    async def execute(self, input_data):
        # Pure transformation
        data = input_data["data"]
        transform = input_data["transform"]  # JavaScript or Python
        
        if transform.startswith("js:"):
            # Execute JavaScript via Node.js or quickjs
            result = await self._run_js(transform[3:], data)
        else:
            # Python expression
            result = eval(transform, {"data": data, "__builtins__": {}})
        
        return ToolResult(success=True, output=result)
```