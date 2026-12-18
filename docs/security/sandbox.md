# Sandbox Security Guide

VYOM's sandbox system provides secure execution environments for plugins and untrusted code.

## Overview

VYOM offers two sandbox modes:

| Mode | Isolation Level | Use Case |
|------|-----------------|----------|
| In-Process | Resource limits only | Trusted plugins, development |
| Subprocess | Full OS isolation | Untrusted plugins, production |

## In-Process Sandbox

```python
from packages.security.sandbox import Sandbox, SandboxConfig, ResourceLimitExceeded

sandbox = Sandbox(SandboxConfig(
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

### Resource Limits

```python
config = SandboxConfig(
    max_memory_mb=128,           # RLIMIT_AS
    max_cpu_percent=50,          # RLIMIT_CPU
    max_execution_time_seconds=30,  # RLIMIT_CPU
    max_concurrent_executions=5, # RLIMIT_NPROC
)
```

### Resource Limits Enforcement

```python
def _set_resource_limits(self):
    if not HAS_RESOURCE:
        return
    
    max_mem = self.config.max_memory_mb * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (max_mem, max_mem))
    resource.setrlimit(resource.RLIMIT_CPU, (self.config.max_execution_time_seconds, self.config.max_execution_time_seconds))
    resource.setrlimit(resource.RLIMIT_NOFILE, (100, 100))
    resource.setrlimit(resource.RLIMIT_NPROC, (10, 10))
```

### Network Access Control

```python
def check_network_access(self, url: str) -> bool:
    if not self.config.allow_network:
        return False
    domain = urlparse(url).netloc
    if self.config.blocked_domains and any(d in domain for d in self.config.blocked_domains):
        return False
    if self.config.allowed_domains and not any(d in domain for d in self.config.allowed_domains):
        return False
    return True
```

### Filesystem Access Control

```python
def check_filesystem_access(self, path: str, write: bool = False) -> bool:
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
```

## Subprocess Sandbox (Stronger Isolation)

```python
from packages.security.sandbox import SubprocessSandbox

sandbox = SubprocessSandbox(SandboxConfig(
    max_memory_mb=256,
    max_execution_time_seconds=60,
    python_path=sys.executable,
))
```

### Subprocess Execution

```python
async def execute(self, tool, input_data, timeout):
    # Write input to temp file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump({"input": input_data, "tool": tool.name}, f)
        input_file = f.name
    
    output_file = tempfile.mktemp(suffix='.json')
    
    try:
        cmd = [
            self.config.python_path,
            "-m", "vyom.plugin_sdk.runner",
            "--tool", tool.__class__.__module__ + "." + tool.__class__.__name__,
            "--input", input_file,
            "--output", output_file,
        ]
        
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(sys.path)
        env["VYOM_SANDBOX"] = "1"
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
            limit=1024 * 1024,
        )
        
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=exec_timeout,
            )
            
            if process.returncode != 0:
                return ToolResult(success=False, error=stderr.decode())
            
            with open(output_file, 'r') as f:
                result = json.load(f)
            
            return ToolResult(success=True, output=result.get("output"))
            
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            return ToolResult(success=False, error="Timeout", metadata={"timeout": True})
```

## Resource Limits

| Resource | Default Limit | Configuration |
|----------|---------------|---------------|
| Memory | 128 MB | `max_memory_mb` |
| CPU Time | 30 seconds | `max_execution_time_seconds` |
| CPU Usage | 50% | `max_cpu_percent` |
| File Descriptors | 100 | RLIMIT_NOFILE |
| Processes | 10 | RLIMIT_NPROC |
| Concurrent Executions | 5 | `max_concurrent_executions` |

## Network Policies

```python
config = SandboxConfig(
    allow_network=True,
    allowed_domains=["api.example.com", "api.openai.com"],
    blocked_domains=["evil.com", "malware.com"],
)

# Check before network calls
if sandbox.check_network_access("https://api.openai.com"):  # True
if sandbox.check_network_access("http://evil.com"):        # False
```

## Filesystem Policies

```python
config = SandboxConfig(
    allow_filesystem_read=True,
    allow_filesystem_write=False,
    allowed_paths=["/app/data", "/tmp/vyom"],
    blocked_paths=["/etc", "/root", "/home", "/proc", "/sys"],
)

# Check before file operations
if sandbox.check_filesystem_access("/app/data/file.txt"):      # True (read)
if sandbox.check_filesystem_access("/etc/passwd"):             # False (blocked)
if sandbox.check_filesystem_access("/app/data/out.txt", True): # False (write disabled)
```

## Subprocess Sandbox (Maximum Isolation)

```python
sandbox = SubprocessSandbox(SandboxConfig(
    max_memory_mb=256,
    max_execution_time_seconds=60,
    python_path=sys.executable,
))
```

### How It Works

1. **Input Serialization** - Input data written to temp file
2. **Subprocess Spawn** - Isolated Python process
3. **Resource Limits** - OS-level limits applied
3. **Execution** - Tool runs in isolated process
4. **Output Capture** - Results written to temp file
4. **Cleanup** - Temp files removed

### Isolation Benefits

- **Memory isolation** - Separate process memory space
- **CPU isolation** - Separate CPU scheduling
- **Filesystem isolation** - Chroot-like restrictions
- **Network isolation** - Separate network namespace (optional)
- **Crash containment** - Crashes don't affect host

## Security Best Practices

### 1. Principle of Least Privilege
```python
config = SandboxConfig(
    allow_network=False,           # Disable unless needed
    allowed_domains=["api.trusted.com"],  # Explicit allowlist
    allow_filesystem_write=False,  # Read-only by default
    allowed_paths=["/app/data"],   # Explicit allowlist
)
```

### 2. Resource Limits
```python
config = SandboxConfig(
    max_memory_mb=64,              # Limit memory
    max_execution_time_seconds=10, # Short timeout
    max_concurrent_executions=2,   # Limit concurrency
)
```

### 3. Network Restrictions
```python
config = SandboxConfig(
    allow_network=True,
    allowed_domains=["api.trusted.com"],
    blocked_domains=["*.internal", "localhost", "127.0.0.1"],
)
```

### 4. Filesystem Restrictions
```python
config = SandboxConfig(
    allow_filesystem_read=True,
    allow_filesystem_write=False,
    allowed_paths=["/app/data", "/tmp/vyom"],
    blocked_paths=["/etc", "/root", "/home", "/proc", "/sys"],
)
```

## Monitoring & Alerting

```python
# Monitor sandbox metrics
metrics = {
    "active_executions": sandbox._active_executions,
    "total_executions": sandbox._total_executions,
    "failed_executions": sandbox._failed_executions,
    "timeouts": sandbox._timeouts,
    "resource_violations": sandbox._resource_violations,
}

# Alert on anomalies
if sandbox._active_executions > config.max_concurrent_executions * 0.8:
    alert("High sandbox utilization")
```

## Testing Sandbox Security

```python
@pytest.mark.asyncio
async def test_network_blocked():
    sandbox = Sandbox(SandboxConfig(
        allow_network=True,
        blocked_domains=["evil.com"],
    ))
    
    assert not sandbox.check_network_access("https://evil.com")
    assert sandbox.check_network_access("https://api.google.com")

@pytest.mark.asyncio
async def test_filesystem_write_blocked():
    sandbox = Sandbox(SandboxConfig(allow_filesystem_write=False))
    assert not sandbox.check_filesystem_access("/tmp/test.txt", write=True)

@pytest.mark.asyncio
async def test_timeout_enforcement():
    sandbox = Sandbox(SandboxConfig(max_execution_time_seconds=1))
    
    async def slow_tool(input_data):
        await asyncio.sleep(5)
        return "done"
    
    tool = MockTool(execute=slow_tool)
    result = await sandbox.execute(tool, {})
    
    assert not result.success
    assert "timed out" in result.error.lower()
```

## Production Checklist

- [ ] Memory limits configured
- [ ] CPU limits configured
- [ ] Execution timeouts set
- [ ] Network allowlist configured
- [ ] Filesystem write disabled (or restricted)
- [ ] Blocked paths configured
- [ ] Concurrent execution limits
- [ ] Timeout enforcement tested
- [ ] Subprocess sandbox for untrusted code
- [ ] Monitoring and alerting configured