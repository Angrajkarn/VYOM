"""Plugin sandbox for secure execution."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable, Awaitable

from .manifest import PluginConfig, Permission
from .base import BaseTool, ToolResult

logger = logging.getLogger(__name__)

# resource module is Unix-only, not available on Windows
try:
    import resource
    HAS_RESOURCE = True
except ImportError:
    resource = None
    HAS_RESOURCE = False


@dataclass
class SandboxConfig:
    """Sandbox configuration."""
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


class SandboxError(Exception):
    """Sandbox execution error."""
    pass


class ResourceLimitExceeded(SandboxError):
    """Resource limit exceeded."""
    pass


class ExecutionTimeout(SandboxError):
    """Execution timed out."""
    pass


class Sandbox:
    """Sandbox for executing plugins safely."""

    def __init__(self, config: Optional[SandboxConfig] = None):
        self.config = config or SandboxConfig()
        self._active_executions = 0
        self._lock = asyncio.Lock()

    async def execute(
        self,
        tool: "BaseTool",
        input_data: Dict[str, Any],
        timeout: Optional[int] = None,
    ) -> ToolResult:
        """Execute a tool in the sandbox."""
        async with self._lock:
            if self._active_executions >= self.config.max_concurrent_executions:
                raise SandboxError("Max concurrent executions reached")
            self._active_executions += 1

        start_time = time.perf_counter()
        try:
            # Set resource limits
            self._set_resource_limits()

            # Execute with timeout
            exec_timeout = timeout or tool.timeout_seconds or self.config.max_execution_time_seconds
            result = await asyncio.wait_for(
                self._execute_tool(tool, input_data),
                timeout=exec_timeout,
            )
            duration_ms = (time.perf_counter() - start_time) * 1000

            return ToolResult(
                success=True,
                output=result,
                duration_ms=duration_ms,
                metadata={"sandboxed": True},
            )

        except asyncio.TimeoutError:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return ToolResult(
                success=False,
                error=f"Execution timed out after {exec_timeout}s",
                duration_ms=duration_ms,
                metadata={"sandboxed": True, "timeout": True},
            )
        except ResourceLimitExceeded as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return ToolResult(
                success=False,
                error=f"Resource limit exceeded: {e}",
                duration_ms=duration_ms,
                metadata={"sandboxed": True, "resource_limit": True},
            )
        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return ToolResult(
                success=False,
                error=f"Sandbox error: {e}",
                duration_ms=duration_ms,
                metadata={"sandboxed": True},
            )
        finally:
            async with self._lock:
                self._active_executions -= 1

    def _set_resource_limits(self):
        """Set resource limits for the current process."""
        if not HAS_RESOURCE:
            return
        try:
            # Memory limit
            max_mem = self.config.max_memory_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (max_mem, max_mem))

            # CPU time limit
            resource.setrlimit(resource.RLIMIT_CPU, (self.config.max_execution_time_seconds, self.config.max_execution_time_seconds))

            # File descriptor limit
            resource.setrlimit(resource.RLIMIT_NOFILE, (100, 100))

            # Process limit
            resource.setrlimit(resource.RLIMIT_NPROC, (10, 10))

        except (ValueError, resource.error) as e:
            logger.warning(f"Could not set resource limits: {e}")

    async def _execute_tool(self, tool: "BaseTool", input_data: Dict[str, Any]) -> Any:
        """Execute the tool."""
        return await tool.execute(input_data)

    def check_network_access(self, url: str) -> bool:
        """Check if network access to URL is allowed."""
        from urllib.parse import urlparse

        if not self.config.allow_network:
            return False

        parsed = urlparse(url)
        domain = parsed.netloc

        if self.config.blocked_domains and any(d in domain for d in self.config.blocked_domains):
            return False

        if self.config.allowed_domains and not any(d in domain for d in self.config.allowed_domains):
            return False

        return True

    def check_filesystem_access(self, path: str, write: bool = False) -> bool:
        """Check if filesystem access is allowed."""
        from pathlib import Path

        path = Path(path).resolve()

        if write and not self.config.allow_filesystem_write:
            return False

        if not self.config.allow_filesystem_read and not write:
            return False

        if self.config.blocked_paths:
            for blocked in self.config.blocked_paths:
                try:
                    if path.is_relative_to(Path(blocked).resolve()):
                        return False
                except ValueError:
                    pass

        if self.config.allowed_paths:
            allowed = False
            for allowed_path in self.config.allowed_paths:
                try:
                    if path.is_relative_to(Path(allowed_path).resolve()):
                        allowed = True
                        break
                except ValueError:
                    pass
            if not allowed:
                return False

        return True


class SubprocessSandbox(Sandbox):
    """Sandbox using subprocess isolation for stronger security."""

    def __init__(self, config: Optional[SandboxConfig] = None):
        super().__init__(config)
        self._process_pool: Dict[int, subprocess.Popen] = {}

    async def execute(
        self,
        tool: "BaseTool",
        input_data: Dict[str, Any],
        timeout: Optional[int] = None,
    ) -> ToolResult:
        """Execute tool in isolated subprocess."""
        exec_timeout = timeout or tool.timeout_seconds or self.config.max_execution_time_seconds

        # Prepare input file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            import json
            json.dump({"input": input_data, "tool": tool.name}, f)
            input_file = f.name

        output_file = tempfile.mktemp(suffix='.json')

        try:
            # Build command
            cmd = [
                self.config.python_path,
                "-m", "vyom.plugin_sdk.runner",
                "--tool", tool.__class__.__module__ + "." + tool.__class__.__name__,
                "--input", input_file,
                "--output", output_file,
            ]

            # Set environment
            env = os.environ.copy()
            env["PYTHONPATH"] = os.pathsep.join(sys.path)
            env["VYOM_SANDBOX"] = "1"

            start_time = time.perf_counter()

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                limit=1024 * 1024,  # 1MB output limit
            )

            self._process_pool[process.pid] = process

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=exec_timeout,
                )
                duration_ms = (time.perf_counter() - start_time) * 1000

                if process.returncode != 0:
                    return ToolResult(
                        success=False,
                        error=stderr.decode() or f"Process exited with code {process.returncode}",
                        duration_ms=duration_ms,
                        metadata={"sandboxed": True, "subprocess": True},
                    )

                # Read output
                with open(output_file, 'r') as f:
                    result = json.load(f)

                return ToolResult(
                    success=True,
                    output=result.get("output"),
                    duration_ms=duration_ms,
                    metadata={"sandboxed": True, "subprocess": True},
                )

            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                duration_ms = (time.perf_counter() - start_time) * 1000
                return ToolResult(
                    success=False,
                    error=f"Execution timed out after {exec_timeout}s",
                    duration_ms=duration_ms,
                    metadata={"sandboxed": True, "timeout": True, "subprocess": True},
                )

        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return ToolResult(
                success=False,
                error=f"Subprocess sandbox error: {e}",
                duration_ms=duration_ms,
                metadata={"sandboxed": True, "subprocess": True},
            )
        finally:
            # Cleanup temp files
            for f in [input_file, output_file]:
                try:
                    os.unlink(f)
                except OSError:
                    pass
            self._process_pool.pop(process.pid, None)


def create_sandbox(
    config: Optional[SandboxConfig] = None,
    use_subprocess: bool = False,
) -> Sandbox:
    """Factory function to create sandbox."""
    if use_subprocess:
        return SubprocessSandbox(config)
    return Sandbox(config)


class ResourceLimitExceeded(SandboxError):
    """Resource limit exceeded."""
    pass


class ExecutionTimeout(SandboxError):
    """Execution timed out."""
    pass


class Sandbox:
    """Sandbox for executing plugin tools safely."""

    def __init__(self, config: Optional[SandboxConfig] = None):
        self.config = config or SandboxConfig()
        self._active_executions = 0
        self._lock = asyncio.Lock()

    async def execute(
        self,
        tool: "BaseTool",
        input_data: Dict[str, Any],
        timeout: Optional[int] = None,
    ) -> ToolResult:
        """Execute a tool in the sandbox."""
        async with self._lock:
            if self._active_executions >= self.config.max_concurrent_executions:
                raise SandboxError("Max concurrent executions reached")
            self._active_executions += 1

        start_time = time.perf_counter()
        try:
            # Set resource limits
            self._set_resource_limits()

            # Execute with timeout
            exec_timeout = timeout or tool.timeout_seconds or self.config.max_execution_time_seconds
            result = await asyncio.wait_for(
                self._execute_tool(tool, input_data),
                timeout=exec_timeout,
            )
            duration_ms = (time.perf_counter() - start_time) * 1000

            return ToolResult(
                success=True,
                output=result,
                duration_ms=duration_ms,
                metadata={"sandboxed": True},
            )

        except asyncio.TimeoutError:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return ToolResult(
                success=False,
                error=f"Execution timed out after {exec_timeout}s",
                duration_ms=duration_ms,
                metadata={"sandboxed": True, "timeout": True},
            )
        except ResourceLimitExceeded as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return ToolResult(
                success=False,
                error=f"Resource limit exceeded: {e}",
                duration_ms=duration_ms,
                metadata={"sandboxed": True, "resource_limit": True},
            )
        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return ToolResult(
                success=False,
                error=f"Sandbox error: {e}",
                duration_ms=duration_ms,
                metadata={"sandboxed": True},
            )
        finally:
            async with self._lock:
                self._active_executions -= 1

    def _set_resource_limits(self):
        """Set resource limits for the current process."""
        try:
            # Memory limit
            max_mem = self.config.max_memory_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (max_mem, max_mem))

            # CPU time limit
            resource.setrlimit(resource.RLIMIT_CPU, (self.config.max_execution_time_seconds, self.config.max_execution_time_seconds))

            # File descriptor limit
            resource.setrlimit(resource.RLIMIT_NOFILE, (100, 100))

            # Process limit
            resource.setrlimit(resource.RLIMIT_NPROC, (10, 10))

        except (ValueError, resource.error) as e:
            logger.warning(f"Could not set resource limits: {e}")

    async def _execute_tool(self, tool: "BaseTool", input_data: Dict[str, Any]) -> Any:
        """Execute the tool."""
        return await tool.execute(input_data)

    def check_network_access(self, url: str) -> bool:
        """Check if network access to URL is allowed."""
        from urllib.parse import urlparse

        if not self.config.allow_network:
            return False

        parsed = urlparse(url)
        domain = parsed.netloc

        if self.config.blocked_domains and any(d in domain for d in self.config.blocked_domains):
            return False

        if self.config.allowed_domains and not any(d in domain for d in self.config.allowed_domains):
            return False

        return True

    def check_filesystem_access(self, path: str, write: bool = False) -> bool:
        """Check if filesystem access is allowed."""
        from pathlib import Path

        path = Path(path).resolve()

        if write and not self.config.allow_filesystem_write:
            return False

        if not self.config.allow_filesystem_read and not write:
            return False

        if self.config.blocked_paths:
            for blocked in self.config.blocked_paths:
                try:
                    if path.is_relative_to(Path(blocked).resolve()):
                        return False
                except ValueError:
                    pass

        if self.config.allowed_paths:
            allowed = False
            for allowed_path in self.config.allowed_paths:
                try:
                    if path.is_relative_to(Path(allowed_path).resolve()):
                        allowed = True
                        break
                except ValueError:
                    pass
            if not allowed:
                return False

        return True


class SubprocessSandbox(Sandbox):
    """Sandbox using subprocess isolation for stronger security."""

    def __init__(self, config: Optional[SandboxConfig] = None):
        super().__init__(config)
        self._process_pool: Dict[int, subprocess.Popen] = {}

    async def execute(
        self,
        tool: "BaseTool",
        input_data: Dict[str, Any],
        timeout: Optional[int] = None,
    ) -> ToolResult:
        """Execute tool in isolated subprocess."""
        exec_timeout = timeout or tool.timeout_seconds or self.config.max_execution_time_seconds

        # Prepare input file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            import json
            json.dump({"input": input_data, "tool": tool.name}, f)
            input_file = f.name

        output_file = tempfile.mktemp(suffix='.json')

        try:
            # Build command
            cmd = [
                self.config.python_path,
                "-m", "vyom.plugin_sdk.runner",
                "--tool", tool.__class__.__module__ + "." + tool.__class__.__name__,
                "--input", input_file,
                "--output", output_file,
            ]

            # Set environment
            env = os.environ.copy()
            env["PYTHONPATH"] = os.pathsep.join(sys.path)
            env["VYOM_SANDBOX"] = "1"

            start_time = time.perf_counter()

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                limit=1024 * 1024,  # 1MB output limit
            )

            self._process_pool[process.pid] = process

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=exec_timeout,
                )
                duration_ms = (time.perf_counter() - start_time) * 1000

                if process.returncode != 0:
                    return ToolResult(
                        success=False,
                        error=stderr.decode() or f"Process exited with code {process.returncode}",
                        duration_ms=duration_ms,
                        metadata={"sandboxed": True, "subprocess": True},
                    )

                # Read output
                with open(output_file, 'r') as f:
                    result = json.load(f)

                return ToolResult(
                    success=True,
                    output=result.get("output"),
                    duration_ms=duration_ms,
                    metadata={"sandboxed": True, "subprocess": True},
                )

            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                duration_ms = (time.perf_counter() - start_time) * 1000
                return ToolResult(
                    success=False,
                    error=f"Execution timed out after {exec_timeout}s",
                    duration_ms=duration_ms,
                    metadata={"sandboxed": True, "timeout": True, "subprocess": True},
                )

        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return ToolResult(
                success=False,
                error=f"Subprocess sandbox error: {e}",
                duration_ms=duration_ms,
                metadata={"sandboxed": True, "subprocess": True},
            )
        finally:
            # Cleanup temp files
            for f in [input_file, output_file]:
                try:
                    os.unlink(f)
                except OSError:
                    pass
            self._process_pool.pop(process.pid, None)


def create_sandbox(
    config: Optional[SandboxConfig] = None,
    use_subprocess: bool = False,
) -> Sandbox:
    """Factory function to create sandbox."""
    if use_subprocess:
        return SubprocessSandbox(config)
    return Sandbox(config)