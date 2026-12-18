# Computer Engine Architecture

VYOM's computer engine provides cross-platform desktop automation via native accessibility APIs.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    ComputerEngine                                │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │ Accessibility│ │   Input     │ │   Screen    │             │
│  │   Backend    │ │  Simulator  │ │  Capture    │             │
│  └──────┬──────┘ └──────┬──────┘ └──────┬──────┘             │
│         │               │               │                      │
│    ┌────┴────┐    ┌─────┴────┐    ┌────┴────┐                │
│    │ Linux   │    │ Windows  │    │ macOS   │                │
│    │ AT-SPI2 │    │ UIA      │    │ AX API  │                │
│    └─────────┘    └──────────┘    └─────────┘                │
└─────────────────────────────────────────────────────────────────┘
```

## Platform Backends

### Linux (AT-SPI2)
```python
class LinuxAccessibility:
    async def find_element(self, selector, role=None, name=None) -> Dict
    async def click_element(self, element, button="left", clicks=1) -> bool
    async def type_text(self, element, text, delay=0.0) -> bool
    async def get_element_bounds(self, element) -> Dict
    async def get_element_text(self, element) -> str
    async def scroll(self, element, direction="down", amount=3) -> bool
    async def get_screen_size(self) -> tuple[int, int]
```

Uses:
- **dogtail** (high-level, preferred)
- **pyatspi** (low-level AT-SPI2)

Features:
- AT-SPI2 integration for GNOME/GTK/Qt apps
- dogtail for high-level operations
- pyatspi for low-level tree traversal
- Works on X11 and Wayland

### Windows (UI Automation)
```python
class WindowsAccessibility:
    async def initialize(self) -> bool  # COM + UIA
    async def find_element(...) -> Dict
    async def click_element(...) -> bool
    async def type_text(...) -> bool
    # ... other methods
```

Uses:
- **comtypes** + **UIAutomationClient**
- UIA tree traversal
- Native Windows accessibility

### macOS (AX API)
```python
class MacAccessibility:
    async def initialize(self) -> bool  # ApplicationServices
    
    async def find_element(...) -> Dict
    async def click_element(...) -> bool
    # ... other methods
```

Uses:
- **ApplicationServices** framework (PyObjC)
- AXUIElement hierarchy
- Native macOS accessibility

## Input Simulation

```python
class BaseInputSimulator:
    async def click(x, y, button="left", clicks=1) -> bool
    async def double_click(x, y) -> bool
    async def right_click(x, y) -> bool
    async def move_to(x, y) -> bool
    async def drag(x1, y1, x2, y2) -> bool
    async def type_text(text, delay=0.0) -> bool
    async def key_press(key, modifiers=[]) -> bool
    async def key_down(key) -> bool
    async def key_up(key) -> bool
    async def scroll(x, y, delta_x=0, delta_y=-3) -> bool
```

### Platform Implementations
| Platform | Backend | Features |
|----------|---------|----------|
| Linux | xdotool / ydotool | X11 + Wayland |
| Windows | pyautogui / win32api | Full support |
| macOS | Quartz/CoreGraphics | CGEventPost |

## Screen Capture

```python
class BaseScreenCapture:
    async def capture(region=None) -> bytes
    async def capture_element(bounds) -> bytes
    async def get_screen_size() -> (width, height)
```

### Platform Backends

| Platform | Primary | Fallback | Notes |
|----------|---------|----------|-------|
| Linux | mss | PIL/Pillow, grim, gnome-screenshot | Wayland: grim |
| Windows | mss | PIL | Best performance |
| macOS | screencapture | CoreGraphics | Native |

### Region Capture
```python
async def capture_element(self, bounds: Dict) -> bytes:
    return await self.capture((
        bounds["x"], bounds["y"],
        bounds["width"], bounds["height"]
    ))
```

## Computer Engine

```python
class ComputerEngine:
    def __init__(self, accessibility, input_simulator, screen_capture, vision_model=None):
        self.accessibility = accessibility
        self.input = input_simulator
        self.screen = screen_capture
        self.vision_model = vision_model
        
        self._strategies = [
            (ComputerStrategy.ACCESSIBILITY_API, self._execute_accessibility),
            (ComputerStrategy.INPUT_SIMULATION, self._execute_input_simulation),
            (ComputerStrategy.SCREEN_CAPTURE, self._execute_screen_capture),
            (ComputerStrategy.VISION_MODEL, self._execute_vision),
        ]

    async def execute(self, action: ComputerAction) -> ToolResult:
        for strategy, handler in self._strategies:
            if not action.can_handle(strategy):
                continue
            try:
                result = await handler(action)
                if result.success:
                    return result
            except Exception:
                continue  # Try next strategy
        return StrategyResult(success=False, error="All strategies failed")
```

## Action Types

```python
@dataclass
class ComputerAction:
    action: str  # click, type, key, scroll, drag, screenshot, wait, find
    selector: Optional[str] = None
    text: Optional[str] = None
    key: Optional[str] = None
    coords: Optional[Tuple[int, int]] = None
    button: str = "left"
    clicks: int = 1
    delay: float = 0.0
    timeout_ms: int = 30000
    params: Dict[str, Any] = field(default_factory=dict)
    fallback: Optional["ComputerAction"] = None
```

Supported actions:
- `click` - Click at coordinates or element
- `double_click` - Double click
- `right_click` - Right click
- `type` - Type text
- `key` - Key press with modifiers
- `key_down` / `key_up` - Key hold/release
- `scroll` - Scroll at position
- `drag` - Drag from (x1,y1) to (x2,y2)
- `move` - Move mouse
- `screenshot` - Capture screen
- `find` - Find element via accessibility
- `get_text` - Get element text
- `get_bounds` - Get element bounds

## Vision Grounding (Fallback)

```python
class VisionGroundingStrategy:
    def __init__(self, engine):
        self.vision_model = engine.vision_model
    
    async def execute(self, page, action):
        # 1. Take screenshot
        screenshot = await page.screenshot(full_page=True)
        
        # 2. Build prompt
        prompt = f"""Find element for: {action.action}
        Selector hint: {action.selector}
        Text hint: {action.text}"""
        
        # 2. Call VLM
        response = await self.vision_model.analyze(screenshot, prompt)
        
        # 3. Execute with found coordinates
        if response.element_found:
            await page.mouse.click(bbox.x + bbox.w/2, bbox.y + bbox.h/2)
```

## Security

### Network Access Control
```python
def check_network_access(self, url: str) -> bool:
    if not self.config.allow_network:
        return False
    domain = urlparse(url).netloc
    if any(d in domain for d in self.config.blocked_domains):
        return False
    if self.config.allowed_domains and not any(d in domain for d in self.config.allowed_domains):
        return False
    return True
```

### Filesystem Access
```python
def check_filesystem_access(self, path: str, write=False) -> bool:
    path = Path(path).resolve()
    if write and not self.config.allow_filesystem_write:
        return False
    if not self.config.allow_filesystem_read and not write:
        return False
    # Check blocked/allowed paths
```

## Sandbox Execution

```python
class Sandbox:
    def __init__(self, config: SandboxConfig):
        self.config = config
    
    async def execute(self, tool, input_data, timeout=None) -> ToolResult:
        async with self._lock:
            if self._active_executions >= self.config.max_concurrent:
                raise SandboxError("Max concurrent reached")
            self._active_executions += 1
        
        try:
            self._set_resource_limits()  # RLIMIT_AS, RLIMIT_CPU, etc.
            result = await asyncio.wait_for(
                self._execute_tool(tool, input_data),
                timeout=timeout or tool.timeout_seconds
            )
            return ToolResult(success=True, output=result, ...)
        except asyncio.TimeoutError:
            return ToolResult(success=False, error="Timeout", ...)
        finally:
            self._active_executions -= 1
```

### Resource Limits
```python
def _set_resource_limits(self):
    max_mem = self.config.max_memory_mb * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (max_mem, max_mem))
    resource.setrlimit(resource.RLIMIT_CPU, (timeout, timeout))
    resource.setrlimit(resource.RLIMIT_NOFILE, (100, 100))
    resource.setrlimit(resource.RLIMIT_NPROC, (10, 10))
```

### Subprocess Sandbox (Stronger Isolation)
```python
class SubprocessSandbox(Sandbox):
    async def execute(self, tool, input_data, timeout):
        # Write input to temp file
        # Spawn isolated subprocess
        # Enforce timeout
        # Read output from file
        # Cleanup
```

## Configuration

```python
@dataclass
class SandboxConfig:
    max_memory_mb: int = 128
    max_cpu_percent: int = 50
    max_execution_time_seconds: int = 30
    max_concurrent_executions: int = 5
    allow_network: bool = True
    allowed_domains: List[str] = []
    blocked_domains: List[str] = []
    allow_filesystem_read: bool = True
    allow_filesystem_write: bool = False
    allowed_paths: List[str] = []
    blocked_paths: List[str] = []
    python_path: str = sys.executable
    enable_seccomp: bool = False  # Linux only
```

## Usage

```python
engine = await create_computer_engine(vision_model=vlm)

# Click
result = await engine.execute(ComputerAction(
    action="click",
    selector="button.submit",
))

# Type
result = await engine.execute(ComputerAction(
    action="type",
    selector="input[name='q']",
    text="search query",
))

# Screenshot
result = await engine.execute(ComputerAction(
    action="screenshot",
))

# Drag
result = await engine.execute(ComputerAction(
    action="drag",
    coords=(100, 100),
    params={"x2": 200, "y2": 200},
))
```

## Performance

| Operation | Linux (AT-SPI2) | Windows (UIA) | macOS (AX) |
|-----------|-----------------|---------------|------------|
| Find element | ~50ms | ~100ms | ~80ms |
| Click | ~30ms | ~50ms | ~40ms |
| Type (100 chars) | ~200ms | ~300ms | ~250ms |
| Screenshot | ~100ms | ~150ms | ~120ms |
| Find + Click | ~100ms | ~200ms | ~150ms |

## Best Practices

1. **Prefer accessibility APIs** - Most reliable, fastest
2. **Use specific selectors** - Role + name > coordinates
3. **Handle dynamic content** - Wait for element state
4. **Cache elements** - Reuse found elements
5. **Clean up resources** - Close contexts, browsers
6. **Handle failures gracefully** - Strategy fallback chain