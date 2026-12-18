"""Plugin manifest definitions for VYOM Plugin SDK."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict


class Permission(str, Enum):
    """Tool/Connector permission levels."""
    COMPUTE = "compute"
    BROWSER = "browser"
    DESKTOP = "desktop"
    FILES = "files"
    NETWORK = "network"
    TERMINAL = "terminal"
    SYSTEM = "system"


class PluginType(str, Enum):
    """Plugin types."""
    TOOL = "tool"
    CONNECTOR = "connector"
    WORKFLOW = "workflow"
    INTEGRATION = "integration"


class ToolSpec(BaseModel):
    """Tool specification for plugin manifest."""
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str
    permission: Permission
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    version: str = "1.0"
    tags: List[str] = Field(default_factory=list)
    requires_approval: bool = False
    timeout_seconds: int = 30
    max_retries: int = 2
    deterministic: bool = False
    examples: List[Dict[str, Any]] = Field(default_factory=list)


class ConnectorSpec(BaseModel):
    """Connector specification for plugin manifest."""
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str
    type: Literal["oauth", "api_key", "basic_auth", "custom"]
    config_schema: Dict[str, Any]
    capabilities: List[str] = Field(default_factory=list)
    rate_limits: Dict[str, int] = Field(default_factory=dict)
    auth_config: Dict[str, Any] = Field(default_factory=dict)


@dataclass
class PluginConfig:
    """Plugin runtime configuration."""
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


class PluginManifest(BaseModel):
    """Complete plugin manifest for registration and discovery."""
    model_config = ConfigDict(extra="forbid")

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
    dependencies: List[str] = Field(default_factory=list)  # Plugin names
    python_requires: str = ">=3.12"
    system_requires: List[str] = Field(default_factory=list)  # System packages

    # Tools and connectors
    tools: List[ToolSpec] = Field(default_factory=list)
    connectors: List[ConnectorSpec] = Field(default_factory=list)

    # Configuration
    config: PluginConfig = Field(default_factory=PluginConfig)

    # Entry points
    entry_point: str  # Module path to plugin class
    main: Optional[str] = None  # For CLI tools

    # Metadata
    tags: List[str] = Field(default_factory=list)
    min_vyom_version: str = "0.1.0"
    max_vyom_version: Optional[str] = None

    # Security
    permissions: List[Permission] = Field(default_factory=list)
    requires_approval: bool = False

    def get_tool_names(self) -> List[str]:
        return [t.name for t in self.tools]

    def get_connector_names(self) -> List[str]:
        return [c.name for c in self.connectors]

    def get_all_permissions(self) -> List[Permission]:
        perms = set(self.permissions)
        for tool in self.tools:
            perms.add(tool.permission)
        return list(perms)


def load_manifest_from_file(path: str) -> PluginManifest:
    """Load plugin manifest from JSON/YAML file."""
    import json
    import yaml
    from pathlib import Path

    path = Path(path)
    content = path.read_text()

    if path.suffix in ('.yaml', '.yml'):
        data = yaml.safe_load(content)
    else:
        data = json.loads(content)

    return PluginManifest(**data)


def validate_manifest(manifest: PluginManifest) -> List[str]:
    """Validate plugin manifest and return list of errors."""
    errors = []

    # Check required fields
    if not manifest.name or not manifest.name.isidentifier():
        errors.append("Plugin name must be a valid Python identifier")

    if not manifest.version:
        errors.append("Version is required")

    if not manifest.entry_point:
        errors.append("Entry point is required")

    # Validate tools
    tool_names = set()
    for tool in manifest.tools:
        if tool.name in tool_names:
            errors.append(f"Duplicate tool name: {tool.name}")
        tool_names.add(tool.name)

        if tool.permission not in Permission:
            errors.append(f"Tool {tool.name}: invalid permission {tool.permission}")

    # Validate connectors
    connector_names = set()
    for conn in manifest.connectors:
        if conn.name in connector_names:
            errors.append(f"Duplicate connector name: {conn.name}")
        connector_names.add(conn.name)

    # Check for name conflicts between tools and connectors
    if tool_names & connector_names:
        errors.append("Tool and connector names must be unique")

    return errors