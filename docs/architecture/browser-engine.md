# Browser Engine Architecture

VYOM's browser engine uses a hybrid multi-strategy approach for robust, fast web automation.

## Strategy Chain

The engine automatically selects the fastest reliable strategy:

```
API Direct → Playwright DOM → CDP → Accessibility Tree → Vision → Computer Use
     │              │            │           │             │            │
     ▼              ▼            ▼           ▼             ▼            ▼
  Fastest      Deterministic  Low-level   Semantic     Visual      Fallback
  (auth APIs)  (selectors)    (CDP)       (a11y tree)  (VLM)       (OS-level)
```

## Strategy Details

### 1. API Direct (`api_direct`)
- Direct authorized API calls
- Fastest, no browser needed
- Requires explicit authorization

### 2. Playwright DOM (`playwright_dom`)
- Standard Playwright actions
- Deterministic selectors (id, data-testid, text)
- Fast, reliable for modern sites

### 3. CDP Low-Level (`cdp_low_level`)
- Chrome DevTools Protocol
- Shadow DOM, iframe piercing
- Network interception, console capture
- Performance metrics

### 4. Accessibility Tree (`a11y_tree`)
- Chromium accessibility tree
- Semantic element matching (role, name, label)
- Resilient to DOM changes
- Screen reader compatible

### 5. Vision Grounding (`vision`)
- Screenshot + VLM (GPT-4V, Claude 3.5, local VLM)
- Visual element detection
- Fallback when selectors fail

### 6. Computer Use (`computer_use`)
- OS-level mouse/keyboard/screen
- Last resort fallback
- Cross-platform (Linux/Windows/macOS)

## Browser Pool

Persistent browser management:

```python
class BrowserPool:
    def __init__(self, config, max_browsers=3, max_contexts=10):
        self.config = config
        self.max_browsers = max_browsers
        self._browsers = []
        self._context_pools = {}
    
    async def get_page(self) -> tuple[Page, BrowserContext, Browser]:
        # Reuse contexts from pool
        # Create new browser if needed
        pass
    
    async def release_page(self, page, context, browser):
        # Return context to pool
        pass
```

Features:
- Pre-warmed browsers for cold-start elimination
- Context pooling (10 contexts per browser)
- Automatic cleanup on shutdown
- Configurable viewport, user-agent, locale

## Strategy Selection

```python
async def execute(self, action: BrowserAction) -> StrategyResult:
    for strategy, handler in self._strategies:
        if not action.can_handle(strategy):
            continue
        
        result = await handler(page, action)
        if result.success:
            return result
    # All failed
    return StrategyResult(success=False, error="All strategies failed")
```

## Self-Healing Selectors

```python
class SelectorHealer:
    def __init__(self):
        self._selector_cache = {}  # selector → {alternatives, last_success}
    
    async def heal(self, page, selector) -> Optional[str]:
        # Try cached alternatives
        cached = self._selector_cache.get(selector, {})
        for alt in cached.get("alternatives", []):
            if await page.locator(alt).count() > 0:
                return alt
        
        # Try accessibility-based lookup
        # Try text-based lookup
        # Try visual grounding
        return None
    
    def cache_selector(self, selector, strategy):
        self._selector_cache[selector] = {
            "selector": selector,
            "strategy": strategy,
            "last_success": time.time(),
        }
```

## Actions

```python
@dataclass
class BrowserAction:
    action: str  # click, type, navigate, extract, wait, scroll, hover
    selector: Optional[str] = None
    url: Optional[str] = None
    text: Optional[str] = None
    timeout_ms: int = 30000
    params: Dict[str, Any] = field(default_factory=dict)
    fallback: Optional["BrowserAction"] = None
```

Supported actions:
- `navigate` - Go to URL
- `click` - Click element
- `type` - Type text
- `extract` - Extract text/attribute
- `wait` - Wait for element/state
- `scroll` - Scroll page/element
- `hover` - Hover element
- `screenshot` - Capture screenshot
- `extract_a11y` - Accessibility tree

## Evidence Collection

Every action produces verifiable evidence:

```python
@dataclass
class StrategyResult:
    success: bool
    output: Any = None
    error: Optional[str] = None
    duration_ms: float = 0
    strategy: BrowserStrategy
    evidence: Dict[str, Any] = field(default_factory=dict)
```

Evidence includes:
- Screenshots (before/after)
- Accessibility tree snapshots
- Network requests/responses
- Console logs
- Element bounding boxes
- Timing metrics

## Configuration

```python
config = BrowserConfig(
    headless=True,
    executable_path="/usr/bin/chromium",
    args=[
        "--disable-background-networking",
        "--disable-background-timer-throttling",
        "--disable-dev-shm-usage",
    ],
    viewport={"width": 1280, "height": 720},
    user_agent="Mozilla/5.0...",
    locale="en-US",
    timezone_id="UTC",
)
```

## Usage

```python
engine = await create_browser_engine(
    headless=True,
    max_browsers=3,
    enable_vision=True,
    vision_model=vlm_model,
)

# Navigate
result = await engine.navigate("https://example.com")

# Click
result = await engine.click("button.submit")

# Type
result = await engine.type("input[name='q']", "search query")

# Extract
result = await engine.extract("article.content", attribute="textContent")

# Wait
result = await engine.wait(".results", state="visible")

# Screenshot
result = await engine.screenshot(full_page=True)

# Accessibility tree
result = await engine.get_accessibility_tree()
```

## Error Handling

- Automatic strategy fallback
- Selector healing on failure
- Exponential backoff retries
- Detailed error reporting with evidence
- Graceful degradation

## Performance

| Strategy | Cold Start | Warm Start | Reliability |
|----------|------------|------------|-------------|
| API Direct | ~50ms | ~10ms | 100% |
| Playwright DOM | ~2s | ~100ms | 95% |
| CDP | ~2s | ~200ms | 90% |
| a11y Tree | ~2s | ~300ms | 85% |
| Vision | ~5s | ~2s | 80% |
| Computer Use | ~10s | ~5s | 70% |

## Best Practices

1. **Prefer deterministic strategies** - Use Playwright DOM when possible
2. **Cache selectors** - Healed selectors persist across runs
3. **Use parallel groups** - Independent steps run concurrently
4. **Collect evidence** - Enables debugging and verification
5. **Handle timeouts** - Set appropriate timeouts per action
6. **Clean up resources** - Release pages back to pool