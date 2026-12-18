# Plugin System Overview

VYOM's plugin system enables extensibility through tools, connectors, and workflows.

## Plugin Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      Plugin System                               │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │   Tool      │  │  Connector  │  │  Workflow   │             │
│  │  Plugins    │  │  Plugins    │  │  Plugins    │             │
│  └──────┬──────┘ └──────┬──────┘ └──────┬──────┘             │
│         │               │               │                      │
│         └───────────────┼───────────────┘                      │
│                         ▼                                      │
│              ┌───────────────────────┐                          │
│              │      Plugin Registry  │                          │
│              │  (Discovery + Loading)│                          │
│              └───────────┬───────────┘                          │
│                         ▼                                      │
│              ┌───────────────────────┐                          │
│              │      Plugin Sandbox   │                          │
│              │  (Isolation + Limits) │                          │
│              └───────────────────────┘                          │
└─────────────────────────────────────────────────────────────────┘
```

## Plugin Types

| Type | Purpose | Interface |
|------|---------|-----------|
| **Tool** | Atomic operations (count, search, click) | `BaseTool` |
| **Connector** | External service integration | `BaseConnector` |
| **Workflow** | Reusable automation templates | JSON + metadata |

## Plugin Manifest

Every plugin requires a `manifest.json`:

```json
{
  "name": "my-plugin",
  "version": "1.0.0",
  "description": "Custom web scraper tool",
  "author": "Your Name",
  "license": "Apache-2.0",
  "homepage": "https://github.com/you/my-plugin",
  "repository": "https://github.com/you/my-plugin",
  "plugin_type": "tool",
  "dependencies": ["requests", "beautifulsoup4"],
  "python_requires": ">=3.12",
  "system_requires": ["chromium"],
  "tools": [
    {
      "name": "scrape",
      "description": "Scrape webpage content",
      "permission": "network",
      "input_schema": {"type": "object", "properties": {"url": {"type": "string"}}},
      "output_schema": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}}},
      "version": "1.0",
      "tags": ["web", "scraping"],
      "requires_approval": true,
      "timeout_seconds": 30,
      "max_retries": 2,
      "deterministic": false,
      "examples": [{"url": "https://example.com", "output": {"title": "Example", "content": "..."}}]
    }
  ],
  "connectors": [],
  "config": {
    "enabled": true,
    "config": {"timeout": 30},
    "resource_limits": {"max_memory_mb": 128, "max_cpu_percent": 50},
    "network_policy": {"allow_outbound": true, "allowed_domains": ["*"]},
    "filesystem_policy": {"allow_read": true, "allow_write": false}
  },
  "tags": ["web", "scraping"],
  "min_vyom_version": "0.1.0"
}
```

## Tool Plugin Development

### BaseTool Interface

```python
from packages.plugin_sdk.base import BaseTool, ToolResult, ToolSpec, Permission

class MyCustomTool(BaseTool):
    @property
    def name(self) -> str:
        return "my_tool"
    
    @property
    def description(self) -> str:
        return "Does something useful"
    
    @property
    def permission(self) -> Permission:
        return Permission.NETWORK
    
    @property
    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "url": {"type": "string", "format": "uri"},
                "selector": {"type": "string", "default": "body"}
            },
            "required": ["url"]
        }
    
    @property
    def output_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "content": {"type": "string"},
                "links": {"type": "array", "items": {"type": "string"}}
            }
        }
    
    @property
    def version(self) -> str:
        return "1.0.0"
    
    @property
    def tags(self) -> List[str]:
        return ["web", "scraping"]
    
    @property
    def requires_approval(self) -> bool:
        return True  # Network access
    
    @property
    def timeout_seconds(self) -> int:
        return 30
    
    @property
    def max_retries(self) -> int:
        return 2
    
    @property
    def deterministic(self) -> bool:
        return False  # Network calls are non-deterministic
    
    async def initialize(self):
        """Initialize resources (HTTP client, etc.)"""
        self.session = aiohttp.ClientSession()
    
    async def shutdown(self):
        """Cleanup resources"""
        await self.session.close()
    
    async def execute(self, input_data: Dict[str, Any]) -> ToolResult:
        url = input_data["url"]
        selector = input_data.get("selector", "body")
        
        try:
            async with self.session.get(url) as resp:
                html = await resp.text()
                soup = BeautifulSoup(html, "html.parser")
                element = soup.select_one(selector)
                content = element.get_text() if element else ""
                title = soup.title.string if soup.title else ""
                
                links = [a.get("href") for a in soup.find_all("a", href=True)]
                
                return ToolResult(
                    success=True,
                    output={"title": title, "content": content, "links": links}
                )
        except Exception as e:
            return ToolResult(success=False, error=str(e))
```

### Tool Registration

```python
class MyPlugin(BasePlugin):
    @property
    def manifest(self) -> PluginManifest:
        return PluginManifest(...)
    
    def register_tool(self, tool_class: Type[BaseTool]):
        self._tools[tool_class().name] = tool_class
    
    def register_connector(self, connector_class: Type[BaseConnector]):
        self._connectors[connector_class().name] = connector_class
    
    async def create_tool(self, tool_name: str) -> Optional[BaseTool]:
        tool_class = self._tools.get(tool_name)
        if not tool_class:
            return None
        tool = tool_class(self.config.get(tool_name, {}))
        await tool.initialize()
        return tool
```

## Connector Plugin Development

### BaseConnector Interface

```python
from packages.plugin_sdk.base import BaseConnector, ToolResult

class MyAPIConnector(BaseConnector):
    @property
    def name(self) -> str:
        return "myapi"
    
    @property
    def description(self) -> str:
        return "Connect to MyAPI service"
    
    @property
    def connector_type(self) -> str:
        return "api_key"
    
    @property
    def capabilities(self) -> List[str]:
        return ["read", "write", "search"]
    
    @property
    def rate_limits(self) -> Dict[str, int]:
        return {"requests_per_minute": 60}
    
    async def initialize(self):
        self.client = httpx.AsyncClient(
            base_url="https://api.myservice.com",
            headers={"Authorization": f"Bearer {self.config.get('api_key')}"}
        )
    
    async def connect(self) -> bool:
        try:
            resp = await self.client.get("/health")
            return resp.status_code == 200
        except:
            return False
    
    async def disconnect(self):
        await self.client.aclose()
    
    async def execute(self, action: str, params: Dict[str, Any]) -> ToolResult:
        if action == "get_resource":
            resp = await self.client.get(f"/resources/{params['id']}")
            return ToolResult(success=True, output=resp.json())
        elif action == "create_resource":
            resp = await self.client.post("/resources", json=params)
            return ToolResult(success=True, output=resp.json())
        return ToolResult(success=False, error=f"Unknown action: {action}")
    
    async def health_check(self) -> bool:
        try:
            resp = await self.client.get("/health")
            return resp.status_code == 200
        except:
            return False
    
    async def shutdown(self):
        await self.client.aclose()
```

### Connector Registration

```python
class MyPlugin(BasePlugin):
    def __init__(self, config):
        super().__init__(config)
        self.register_tool(MyTool)
        self.register_connector(MyAPIConnector)
    
    @property
    def manifest(self) -> PluginManifest:
        return PluginManifest(
            name="my-plugin",
            version="1.0.0",
            plugin_type=PluginType.INTEGRATION,
            tools=[...],
            connectors=[ConnectorSpec(
                name="myapi",
                description="MyAPI integration",
                type="api_key",
                config_schema={...},
                capabilities=["read", "write"],
                rate_limits={"requests_per_minute": 60},
                auth_config={"type": "bearer_token"},
            )],
            ...
        )
```

## Plugin Sandbox

### In-Process Sandbox (Default)

```python
sandbox = Sandbox(SandboxConfig(
    max_memory_mb=128,
    max_cpu_percent=50,
    max_execution_time_seconds=30,
    max_concurrent_executions=5,
    allow_network=True,
    allowed_domains=["api.example.com"],
    allow_filesystem_read=True,
    allow_filesystem_write=False,
    allowed_paths=["/app/data"],
))

result = await sandbox.execute(tool, input_data)
```

### Subprocess Sandbox (Stronger Isolation)

```python
sandbox = SubprocessSandbox(config)
result = await sandbox.execute(tool, input_data)
# Runs in isolated subprocess with resource limits
```

### Resource Limits

```python
config = SandboxConfig(
    max_memory_mb=128,
    max_cpu_percent=50,
    max_execution_time_seconds=30,
    max_concurrent_executions=5,
    allow_network=True,
    allowed_domains=["api.example.com"],
    blocked_domains=["evil.com"],
    allow_filesystem_read=True,
    allow_filesystem_write=False,
    allowed_paths=["/app/data"],
    blocked_paths=["/etc", "/root"],
)
```

## Plugin Distribution

### Package Structure
```
my-plugin/
├── manifest.json
├── pyproject.toml
├── README.md
├── LICENSE
├── src/
│   └── my_plugin/
│       ├── __init__.py
│       ├── manifest.py
│       ├── tools/
│       │   ├── __init__.py
│       │   └── my_tool.py
│       └── connectors/
│           ├── __init__.py
│           └── my_connector.py
└── tests/
    ├── test_tool.py
    └── test_connector.py
```

### pyproject.toml
```toml
[build-system]
requires = ["setuptools>=61.0"]
build-backend = "setuptools.build_meta"

[project]
name = "vyom-my-plugin"
version = "1.0.0"
description = "Custom VYOM plugin"
authors = [{name = "Your Name", email = "you@example.com"}]
license = {text = "Apache-2.0"}
readme = "README.md"
requires-python = ">=3.12"
dependencies = [
    "vyom-plugin-sdk>=0.1.0",
    "httpx>=0.27",
    "beautifulsoup4>=4.12",
]

[project.optional-dependencies]
dev = ["pytest", "pytest-asyncio", "ruff", "mypy"]

[tool.setuptools.packages.find]
where = ["src"]
```

## Plugin Registry

```python
registry = PluginRegistry(plugin_dirs=[Path("./plugins")])
await registry.initialize()

# List all plugins
plugins = registry.list_plugins()

# Get specific tool
tool = registry.get_tool("my-plugin", "my_tool")

# Get connector
conn = registry.get_connector("my-plugin", "myapi")

# Enable/disable
await registry.enable_plugin("my-plugin")
await registry.disable_plugin("my-plugin")

# Reload
await registry.reload_plugin("my-plugin")
```

## Testing Plugins

```python
import pytest
from my_plugin.tools import MyTool

@pytest.fixture
async def tool():
    tool = MyTool({})
    await tool.initialize()
    yield tool
    await tool.shutdown()

@pytest.mark.asyncio
async def test_my_tool(tool):
    result = await tool.execute({"url": "https://example.com"})
    assert result.success
    assert "title" in result.output
    assert "Example" in result.output["title"]
```

## Best Practices

1. **Minimal permissions** - Request only needed permissions
2. **Deterministic when possible** - Easier testing/debugging
3. **Handle errors gracefully** - Return ToolResult with error
3. **Clean up resources** - Implement shutdown()
3. **Validate inputs** - Use Pydantic models
3. **Document examples** - Help users understand usage
3. **Version properly** - Semantic versioning
3. **Test thoroughly** - Unit + integration tests

## Publishing

```bash
# Build
pip install build
python -m build

# Publish to PyPI
twine upload dist/*

# Or install locally
pip install ./dist/vyom_my_plugin-1.0.0.tar.gz
```

## Plugin Marketplace

Future: VYOM will include a plugin marketplace for discovering and installing plugins directly from the UI.