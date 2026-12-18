# Plugin SDK API Reference

Complete reference for VYOM's Plugin SDK for extending functionality with custom tools, connectors, and workflows.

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

## Core Components

### PluginManifest

Complete plugin definition with metadata, tools, and connectors.

```python
@dataclass
class PluginManifest:
    # Metadata
    name: str
    version: str
    description: str
    author: str
    license: str = "Apache-2.0"
    homepage: Optional[str] = None
    repository: Optional[str] = None
    plugin_type: PluginType = PluginType.TOOL
    
    # Dependencies
    dependencies: List[str] = field(default_factory=list)
    python_requires: str = ">=3.12"
    system_requires: List[str] = field(default_factory=list)
    
    # Tools and connectors
    tools: List[ToolSpec] = field(default_factory=list)
    connectors: List[ConnectorSpec] = field(default_factory=list)
    
    # Configuration
    config: PluginConfig = field(default_factory=PluginConfig)
    
    # Entry points
    entry_point: str
    main: Optional[str] = None
    
    # Metadata
    tags: List[str] = field(default_factory=list)
    min_vyom_version: str = "0.1.0"
    max_vyom_version: Optional[str] = None
```

### PluginConfig

```python
@dataclass
class PluginConfig:
    enabled: bool = True
    config: Dict[str, Any] = field(default_factory=dict)
    resource_limits: Dict[str, Any] = field(default_factory=lambda: {
        "max_memory_mb": 128,
        "max_cpu_percent": 50,
        "max_execution_time_seconds": 30,
        "max_concurrent_executions": 5,
    })
    network_policy: Dict[str, Any] = field(default_factory=lambda: {
        "allow_outbound": True,
        "allowed_domains": [],
        "blocked_domains": [],
    })
    filesystem_policy: Dict[str, Any] = field(default_factory=lambda: {
        "allow_read": True,
        "allow_write": False,
        "allowed_paths": [],
        "blocked_paths": [],
    })
```

### PluginType

```python
class PluginType(Enum):
    TOOL = "tool"
    CONNECTOR = "connector"
    WORKFLOW = "workflow"
    INTEGRATION = "integration"
```

## Plugin Registry

Central registry for discovering, loading, and managing plugins.

```python
from packages.plugin_sdk import PluginRegistry, create_registry

registry = create_registry(
    plugin_dirs=[Path("./plugins"), Path("/opt/vyom/plugins")],
    config={"allow_unverified": False}
)
await registry.initialize()
```

### Registry Methods

```python
class PluginRegistry:
    def add_plugin_dir(self, path: Path):
        """Add a directory to search for plugins."""
    
    async def initialize(self):
        """Discover and load all plugins."""
    
    async def enable_plugin(self, name: str) -> bool:
        """Enable a plugin by name."""
    
    async def disable_plugin(self, name: str) -> bool:
        """Disable a plugin by name."""
    
    async def reload_plugin(self, name: str) -> bool:
        """Reload a plugin (disable then enable)."""
    
    def get_plugin(self, name: str) -> Optional[LoadedPlugin]:
        """Get a loaded plugin by name."""
    
    def get_tool(self, plugin_name: str, tool_name: str) -> Optional[BaseTool]:
        """Get a tool by plugin and tool name."""
    
    def get_connector(self, plugin_name: str, connector_name: str) -> Optional[BaseConnector]:
        """Get a connector by plugin and connector name."""
    
    def list_plugins(self) -> List[Dict[str, Any]]:
        """List all loaded plugins with metadata."""
    
    def list_tools(self) -> List[Dict[str, Any]]:
        """List all available tools across all plugins."""
    
    def list_connectors(self) -> List[Dict[str, Any]]:
        """List all available connectors across all plugins."""
    
    async def shutdown(self):
        """Shutdown all plugins and cleanup."""
```

### LoadedPlugin

```python
@dataclass
class LoadedPlugin:
    manifest: PluginManifest
    plugin_class: Type[BasePlugin]
    instance: Optional[BasePlugin] = None
    tools: Dict[str, BaseTool] = field(default_factory=dict)
    connectors: Dict[str, BaseConnector] = field(default_factory=dict)
    enabled: bool = True
    load_error: Optional[str] = None
```

## BasePlugin

Abstract base class for all plugins.

```python
class BasePlugin(ABC):
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._tools: Dict[str, Type[BaseTool]] = {}
        self._connectors: Dict[str, Type[BaseConnector]] = {}
        self._initialized = False
    
    @property
    @abstractmethod
    def manifest(self) -> PluginManifest:
        """Plugin manifest."""
    
    def register_tool(self, tool_class: Type[BaseTool]):
        """Register a tool class."""
        self._tools[tool_class().name] = tool_class
    
    def register_connector(self, connector_class: Type[BaseConnector]):
        """Register a connector class."""
        self._connectors[connector_class().name] = connector_class
    
    async def initialize(self):
        """Initialize the plugin."""
        self._initialized = True
    
    async def shutdown(self):
        """Shutdown the plugin."""
        self._initialized = False
    
    async def create_tool(self, tool_name: str) -> Optional[BaseTool]:
        """Create a tool instance by name."""
    
    async def create_connector(self, connector_name: str) -> Optional[BaseConnector]:
        """Create a connector instance by name."""
    
    def get_tool_class(self, tool_name: str) -> Optional[Type[BaseTool]]:
        return self._tools.get(tool_name)
    
    def get_connector_class(self, connector_name: str) -> Optional[Type[BaseConnector]]:
        return self._connectors.get(connector_name)
    
    def list_tools(self) -> List[str]:
        return list(self._tools.keys())
    
    def list_connectors(self) -> List[str]:
        return list(self._connectors.keys())
```

## ToolSpec

```python
@dataclass
class ToolSpec:
    name: str
    description: str
    permission: Literal["compute", "browser", "desktop", "files", "network", "terminal", "system"]
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    version: str = "1.0"
    tags: List[str] = field(default_factory=list)
    requires_approval: bool = False
    timeout_seconds: int = 30
    max_retries: int = 2
    deterministic: bool = False
    examples: List[Dict[str, Any]] = field(default_factory=list)
```

## ConnectorSpec

```python
@dataclass
class ConnectorSpec:
    name: str
    description: str
    type: Literal["oauth", "api_key", "basic_auth", "custom"]
    config_schema: Dict[str, Any]
    capabilities: List[str] = field(default_factory=list)
    rate_limits: Dict[str, int] = field(default_factory=dict)
    auth_config: Dict[str, Any] = field(default_factory=dict)
```

## BaseTool

```python
class BaseTool(ABC):
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._initialized = False
    
    @property
    @abstractmethod
    def name(self) -> str:
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        pass
    
    @property
    @abstractmethod
    def permission(self) -> ToolPermission:
        pass
    
    @property
    @abstractmethod
    def input_schema(self) -> Dict[str, Any]:
        pass
    
    @property
    @abstractmethod
    def output_schema(self) -> Dict[str, Any]:
        pass
    
    @property
    def version(self) -> str:
        return "1.0"
    
    @property
    def tags(self) -> List[str]:
        return []
    
    @property
    def requires_approval(self) -> bool:
        return self.permission in (ToolPermission.NETWORK, ToolPermission.FILES, ToolPermission.DESKTOP)
    
    @property
    def timeout_seconds(self) -> int:
        return 30
    
    @property
    def max_retries(self) -> int:
        return 2
    
    @property
    def deterministic(self) -> bool:
        return False
    
    async def initialize(self):
        self._initialized = True
    
    async def shutdown(self):
        self._initialized = False
    
    @abstractmethod
    async def execute(self, input_data: Dict[str, Any]) -> ToolResult:
        pass
    
    async def verify(self, input_data: Dict[str, Any], output: Any) -> bool:
        return True
```

## BaseConnector

```python
class BaseConnector(ABC):
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._initialized = False
        self._connected = False
    
    @property
    @abstractmethod
    def name(self) -> str:
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        pass
    
    @property
    @abstractmethod
    def connector_type(self) -> str:
        pass
    
    @property
    def capabilities(self) -> List[str]:
        return []
    
    @property
    def rate_limits(self) -> Dict[str, int]:
        return {}
    
    async def initialize(self):
        self._initialized = True
    
    async def connect(self) -> bool:
        self._connected = True
        return True
    
    async def disconnect(self):
        self._connected = False
    
    @abstractmethod
    async def execute(self, action: str, params: Dict[str, Any]) -> ToolResult:
        pass
    
    async def health_check(self) -> bool:
        return self._connected
    
    async def shutdown(self):
        await self.disconnect()
```

## Sandbox

Secure execution environment for plugins.

```python
from packages.plugin_sdk.sandbox import create_sandbox, Sandbox, SandboxConfig, ResourceLimitExceeded

sandbox = create_sandbox(SandboxConfig(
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
))

result = await sandbox.execute(tool, input_data)
```

### SandboxConfig

```python
@dataclass
class SandboxConfig:
    max_memory_mb: int = 128
    max_cpu_percent: int = 50
    max_execution_time_seconds: int = 30
    max_concurrent_executions: int = 5
    allow_network: bool = True
    allowed_domains: List[str] = field(default_factory=list)
    blocked_domains: List[str] = field(default_factory=list)
    allow_filesystem_read: bool = True
    allow_filesystem_write: bool = False
    allowed_paths: List[str] = field(default_factory=list)
    blocked_paths: List[str] = field(default_factory=list)
    python_path: str = sys.executable
```

### Sandbox Errors

```python
class SandboxError(Exception):
    pass

class ResourceLimitExceeded(SandboxError):
    pass

class ExecutionTimeout(SandboxError):
    pass
```

## Factory Functions

```python
# Create registry
registry = create_registry(
    plugin_dirs=[Path("./plugins"), Path("/opt/vyom/plugins")],
    config={"allow_unverified": False}
)

# Create sandbox
sandbox = create_sandbox(
    config=SandboxConfig(max_memory_mb=128),
    use_subprocess=True  # Stronger isolation
)

# Load manifest
manifest = load_manifest_from_file("manifest.json")
errors = validate_manifest(manifest)
if errors:
    raise ValueError(f"Invalid manifest: {errors}")
```

## Plugin Development Workflow

### 1. Create Plugin Structure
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

### 2. Define Manifest
```python
# src/my_plugin/manifest.py
from packages.plugin_sdk.manifest import PluginManifest, ToolSpec, ConnectorSpec, PluginConfig, PluginType, Permission

MANIFEST = PluginManifest(
    name="my-plugin",
    version="1.0.0",
    description="My custom VYOM plugin",
    author="Your Name",
    license="Apache-2.0",
    plugin_type=PluginType.INTEGRATION,
    tools=[
        ToolSpec(
            name="my_tool",
            description="Does something useful",
            permission=Permission.NETWORK,
            input_schema={"type": "object", "properties": {"url": {"type": "string"}}},
            output_schema={"type": "object"},
            requires_approval=True,
            timeout_seconds=30,
        )
    ],
    connectors=[
        ConnectorSpec(
            name="myapi",
            description="MyAPI integration",
            type="api_key",
            config_schema={"type": "object", "properties": {"api_key": {"type": "string"}}},
            capabilities=["read", "write"],
        )
    ],
    config=PluginConfig(
        enabled=True,
        config={"default_timeout": 30},
    ),
    entry_point="my_plugin:MyPlugin",
)
```

### 3. Implement Plugin
```python
# src/my_plugin/__init__.py
from packages.plugin_sdk.base import BasePlugin
from .tools import MyTool
from .connectors import MyConnector

class MyPlugin(BasePlugin):
    @property
    def manifest(self):
        from .manifest import MANIFEST
        return MANIFEST
    
    def __init__(self, config=None):
        super().__init__(config)
        self.register_tool(MyTool)
        self.register_connector(MyConnector)
```

### 4. Package and Distribute
```toml
# pyproject.toml
[build-system]
requires = ["setuptools>=61.0"]
build-backend = "setuptools.build_meta"

[project]
name = "vyom-my-plugin"
version = "1.0.0"
description = "My VYOM plugin"
license = {text = "Apache-2.0"}
requires-python = ">=3.12"
dependencies = [
    "vyom-plugin-sdk>=0.1.0",
    "httpx>=0.27",
]

[project.optional-dependencies]
dev = ["pytest", "pytest-asyncio", "ruff"]

[tool.setuptools.packages.find]
where = ["src"]
```