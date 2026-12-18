"""Base classes for VYOM plugins, tools, and connectors."""

from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Type

from .manifest import PluginManifest, ToolSpec, ConnectorSpec, PluginConfig, Permission

logger = logging.getLogger(__name__)


@dataclass
class ToolResult:
    """Result of tool execution."""
    success: bool
    output: Any = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = None
    duration_ms: float = 0

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class BaseTool(ABC):
    """Base class for plugin tools."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._initialized = False

    @property
    @abstractmethod
    def name(self) -> str:
        """Tool name (must match manifest)."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Tool description."""
        pass

    @property
    @abstractmethod
    def permission(self) -> Permission:
        """Tool permission level."""
        pass

    @property
    @abstractmethod
    def input_schema(self) -> Dict[str, Any]:
        """JSON Schema for tool input."""
        pass

    @property
    @abstractmethod
    def output_schema(self) -> Dict[str, Any]:
        """JSON Schema for tool output."""
        pass

    @property
    def version(self) -> str:
        return "1.0"

    @property
    def tags(self) -> List[str]:
        return []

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
        return False

    async def initialize(self):
        """Initialize the tool."""
        self._initialized = True

    async def shutdown(self):
        """Shutdown the tool."""
        self._initialized = False

    @abstractmethod
    async def execute(self, input_data: Dict[str, Any]) -> ToolResult:
        """Execute the tool with input data."""
        pass

    async def verify(self, input_data: Dict[str, Any], output: Any) -> bool:
        """Verify tool execution result. Override for custom verification."""
        return True


class BaseConnector(ABC):
    """Base class for plugin connectors."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._initialized = False
        self._connected = False

    @property
    @abstractmethod
    def name(self) -> str:
        """Connector name."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Connector description."""
        pass

    @property
    @abstractmethod
    def connector_type(self) -> str:
        """Connector type (oauth, api_key, basic_auth, custom)."""
        pass

    @property
    def capabilities(self) -> List[str]:
        return []

    @property
    def rate_limits(self) -> Dict[str, int]:
        return {}

    async def initialize(self):
        """Initialize the connector."""
        self._initialized = True

    async def connect(self) -> bool:
        """Establish connection."""
        self._connected = True
        return True

    async def disconnect(self):
        """Close connection."""
        self._connected = False

    @property
    def is_connected(self) -> bool:
        return self._connected

    @abstractmethod
    async def execute(self, action: str, params: Dict[str, Any]) -> ToolResult:
        """Execute an action on the connector."""
        pass

    async def health_check(self) -> bool:
        """Check connector health."""
        return self._connected

    async def shutdown(self):
        """Shutdown the connector."""
        await self.disconnect()
        self._initialized = False


class BasePlugin(ABC):
    """Base class for VYOM plugins."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._tools: Dict[str, Type[BaseTool]] = {}
        self._connectors: Dict[str, Type[BaseConnector]] = {}
        self._initialized = False

    @property
    @abstractmethod
    def manifest(self) -> "PluginManifest":
        """Plugin manifest."""
        pass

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
        tool_class = self._tools.get(tool_name)
        if not tool_class:
            logger.warning(f"Tool {tool_name} not registered in plugin")
            return None

        try:
            tool = tool_class(self.config.get(tool_name, {}))
            await tool.initialize()
            return tool
        except Exception as e:
            logger.error(f"Failed to create tool {tool_name}: {e}")
            return None

    async def create_connector(self, connector_name: str) -> Optional[BaseConnector]:
        """Create a connector instance by name."""
        connector_class = self._connectors.get(connector_name)
        if not connector_class:
            logger.warning(f"Connector {connector_name} not registered in plugin")
            return None

        try:
            connector = connector_class(self.config.get(connector_name, {}))
            await connector.initialize()
            connected = await connector.connect()
            if not connected:
                logger.error(f"Failed to connect connector {connector_name}")
                return None
            return connector
        except Exception as e:
            logger.error(f"Failed to create connector {connector_name}: {e}")
            return None

    def get_tool_class(self, tool_name: str) -> Optional[Type[BaseTool]]:
        """Get a tool class by name."""
        return self._tools.get(tool_name)

    def get_connector_class(self, connector_name: str) -> Optional[Type[BaseConnector]]:
        """Get a connector class by name."""
        return self._connectors.get(connector_name)

    def list_tools(self) -> List[str]:
        return list(self._tools.keys())

    def list_connectors(self) -> List[str]:
        return list(self._connectors.keys())