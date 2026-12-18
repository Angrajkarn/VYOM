"""Plugin registry for VYOM Plugin SDK."""

from __future__ import annotations

import asyncio
import importlib
import importlib.util
import json
import logging
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Type

from .manifest import PluginManifest, PluginConfig, Permission, PluginType, load_manifest_from_file, validate_manifest
from .base import BasePlugin, BaseTool, BaseConnector

logger = logging.getLogger(__name__)


@dataclass
class LoadedPlugin:
    """Information about a loaded plugin."""
    manifest: PluginManifest
    plugin_class: Type[BasePlugin]
    instance: Optional[BasePlugin] = None
    tools: Dict[str, BaseTool] = field(default_factory=dict)
    connectors: Dict[str, BaseConnector] = field(default_factory=dict)
    enabled: bool = True
    load_error: Optional[str] = None


class PluginRegistry:
    """Registry for managing VYOM plugins."""

    def __init__(
        self,
        plugin_dirs: Optional[List[Path]] = None,
        config: Optional[Dict[str, Any]] = None,
    ):
        self.plugin_dirs = plugin_dirs or [Path.cwd() / "plugins"]
        self.config = config or {}
        self._plugins: Dict[str, LoadedPlugin] = {}
        self._tools: Dict[str, BaseTool] = {}
        self._connectors: Dict[str, BaseConnector] = {}
        self._lock = threading.RLock()
        self._initialized = False

    def add_plugin_dir(self, path: Path):
        """Add a directory to search for plugins."""
        with self._lock:
            if path not in self.plugin_dirs:
                self.plugin_dirs.append(path)

    async def initialize(self):
        """Discover and load all plugins."""
        if self._initialized:
            return

        with self._lock:
            for plugin_dir in self.plugin_dirs:
                if plugin_dir.exists():
                    await self._discover_plugins(plugin_dir)

            # Initialize enabled plugins
            for name, plugin in self._plugins.items():
                if plugin.enabled and plugin.manifest.config.enabled:
                    await self._initialize_plugin(name)

            self._initialized = True

    async def _discover_plugins(self, plugin_dir: Path):
        """Discover plugins in a directory."""
        for entry in plugin_dir.iterdir():
            if entry.is_dir() and not entry.name.startswith('.'):
                manifest_path = entry / "manifest.json"
                if manifest_path.exists():
                    try:
                        manifest = load_manifest_from_file(str(manifest_path))
                        errors = validate_manifest(manifest)
                        if errors:
                            logger.warning(f"Plugin {manifest.name} has validation errors: {errors}")
                            continue

                        # Load plugin class
                        plugin_class = self._load_plugin_class(entry, manifest.entry_point)
                        if plugin_class:
                            loaded = LoadedPlugin(
                                manifest=manifest,
                                plugin_class=plugin_class,
                            )
                            with self._lock:
                                self._plugins[manifest.name] = loaded
                            logger.info(f"Discovered plugin: {manifest.name} v{manifest.version}")
                        else:
                            logger.warning(f"Could not load plugin class for {manifest.name}")
                    except Exception as e:
                        logger.error(f"Failed to discover plugin in {entry}: {e}")

    def _load_plugin_class(self, plugin_dir: Path, entry_point: str) -> Optional[Type[BasePlugin]]:
        """Load plugin class from entry point."""
        try:
            # Add plugin directory to Python path
            if str(plugin_dir) not in sys.path:
                sys.path.insert(0, str(plugin_dir))

            # Parse entry point (format: "module:ClassName" or "module.submodule.ClassName")
            if ':' in entry_point:
                module_name, class_name = entry_point.split(':', 1)
            else:
                parts = entry_point.split('.')
                module_name = '.'.join(parts[:-1])
                class_name = parts[-1]

            module = importlib.import_module(module_name)
            plugin_class = getattr(module, class_name)

            # Verify it's a BasePlugin subclass
            if not issubclass(plugin_class, BasePlugin):
                logger.error(f"Plugin class {entry_point} is not a BasePlugin subclass")
                return None

            return plugin_class

        except Exception as e:
            logger.error(f"Failed to load plugin class {entry_point}: {e}")
            return None

    async def _initialize_plugin(self, name: str):
        """Initialize a plugin instance."""
        loaded = self._plugins.get(name)
        if not loaded:
            return

        try:
            # Create instance with config
            instance = loaded.plugin_class(loaded.manifest.config.config)
            loaded.instance = instance

            # Initialize plugin
            await instance.initialize()

            # Register tools
            for tool_spec in loaded.manifest.tools:
                tool = await instance.create_tool(tool_spec.name)
                if tool:
                    loaded.tools[tool_spec.name] = tool
                    self._register_tool(manifest.name, tool_spec.name, tool)

            # Register connectors
            for conn_spec in loaded.manifest.connectors:
                connector = await instance.create_connector(conn_spec.name)
                if connector:
                    loaded.connectors[conn_spec.name] = connector
                    self._register_connector(manifest.name, conn_spec.name, connector)

            logger.info(f"Initialized plugin: {name} with {len(loaded.tools)} tools, {len(loaded.connectors)} connectors")

        except Exception as e:
            loaded.load_error = str(e)
            logger.error(f"Failed to initialize plugin {name}: {e}")

    def _register_tool(self, plugin_name: str, tool_name: str, tool: BaseTool):
        """Register a tool in the global registry."""
        key = f"{plugin_name}.{tool_name}"
        self._tools[key] = tool
        logger.debug(f"Registered tool: {key}")

    def _register_connector(self, plugin_name: str, connector_name: str, connector: BaseConnector):
        """Register a connector in the global registry."""
        key = f"{plugin_name}.{connector_name}"
        self._connectors[key] = connector
        logger.debug(f"Registered connector: {key}")

    def get_plugin(self, name: str) -> Optional[LoadedPlugin]:
        """Get a loaded plugin by name."""
        with self._lock:
            return self._plugins.get(name)

    def get_tool(self, plugin_name: str, tool_name: str) -> Optional[BaseTool]:
        """Get a tool by plugin and tool name."""
        with self._lock:
            return self._tools.get(f"{plugin_name}.{tool_name}")

    def get_connector(self, plugin_name: str, connector_name: str) -> Optional[BaseConnector]:
        """Get a connector by plugin and connector name."""
        with self._lock:
            return self._connectors.get(f"{plugin_name}.{connector_name}")

    def list_plugins(self) -> List[Dict[str, Any]]:
        """List all loaded plugins."""
        with self._lock:
            return [
                {
                    "name": p.manifest.name,
                    "version": p.manifest.version,
                    "description": p.manifest.description,
                    "author": p.manifest.author,
                    "type": p.manifest.plugin_type.value,
                    "enabled": p.enabled,
                    "tools": list(p.tools.keys()),
                    "connectors": list(p.connectors.keys()),
                    "permissions": [p.value for p in p.manifest.get_all_permissions()],
                    "load_error": p.load_error,
                }
                for p in self._plugins.values()
            ]

    def list_tools(self) -> List[Dict[str, Any]]:
        """List all available tools."""
        with self._lock:
            return [
                {
                    "name": tool.name,
                    "plugin": plugin_name,
                    "description": tool.description,
                    "permission": tool.permission.value,
                    "input_schema": tool.input_schema,
                    "output_schema": tool.output_schema,
                }
                for key, tool in self._tools.items()
                for plugin_name in [key.split('.')[0]]
            ]

    def list_connectors(self) -> List[Dict[str, Any]]:
        """List all available connectors."""
        with self._lock:
            return [
                {
                    "name": conn.name,
                    "plugin": plugin_name,
                    "description": conn.description,
                    "type": conn.connector_type,
                    "capabilities": conn.capabilities,
                }
                for key, conn in self._connectors.items()
                for plugin_name in [key.split('.')[0]]
            ]

    async def enable_plugin(self, name: str) -> bool:
        """Enable a plugin."""
        with self._lock:
            loaded = self._plugins.get(name)
            if not loaded:
                return False
            loaded.enabled = True
            await self._initialize_plugin(name)
            return True

    async def disable_plugin(self, name: str) -> bool:
        """Disable a plugin."""
        with self._lock:
            loaded = self._plugins.get(name)
            if not loaded:
                return False

            loaded.enabled = False

            # Shutdown plugin
            if loaded.instance:
                await loaded.instance.shutdown()

            # Unregister tools and connectors
            for tool_name in list(loaded.tools.keys()):
                self._unregister_tool(loaded.manifest.name, tool_name)
            for conn_name in list(loaded.connectors.keys()):
                self._unregister_connector(loaded.manifest.name, conn_name)

            return True

    def _unregister_tool(self, plugin_name: str, tool_name: str):
        """Unregister a tool."""
        key = f"{plugin_name}.{tool_name}"
        self._tools.pop(key, None)

    def _unregister_connector(self, plugin_name: str, connector_name: str):
        """Unregister a connector."""
        key = f"{plugin_name}.{connector_name}"
        self._connectors.pop(key, None)

    async def reload_plugin(self, name: str) -> bool:
        """Reload a plugin (disable then enable)."""
        await self.disable_plugin(name)
        return await self.enable_plugin(name)

    async def shutdown(self):
        """Shutdown all plugins."""
        with self._lock:
            for name, loaded in self._plugins.items():
                if loaded.instance:
                    try:
                        await loaded.instance.shutdown()
                    except Exception as e:
                        logger.error(f"Error shutting down plugin {name}: {e}")

            self._plugins.clear()
            self._tools.clear()
            self._connectors.clear()
            self._initialized = False


def create_registry(
    plugin_dirs: Optional[List[Path]] = None,
    config: Optional[Dict[str, Any]] = None,
) -> PluginRegistry:
    """Factory function to create plugin registry."""
    return PluginRegistry(plugin_dirs, config)