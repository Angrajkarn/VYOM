# Browser Engine API Reference

Complete reference for VYOM's hybrid browser automation engine.

## BrowserEngine

Main entry point for browser automation.

```python
from packages.browser_engine import create_browser_engine

engine = await create_browser_engine(
    headless=True,
    max_browsers=3,
    enable_vision=True,
    vision_model=vlm_model,
)
```

## Configuration

### BrowserConfig

```python
@dataclass
class BrowserConfig:
    headless: bool = True
    executable_path: Optional[str] = None
    args: List[str] = field(default_factory=lambda: [
        "--disable-background-networking",
        "--disable-background-timer-throttling",
        "--disable-dev-shm-usage",
    ])
    viewport: Dict[str, int] = field(default_factory=lambda: {"width": 1280, "height": 720})
    user_agent: Optional[str] = None
    locale: str = "en-US"
    timezone_id: str = "UTC"
    permissions: List[str] = field(default_factory=list)
```

## BrowserAction

```python
@dataclass
class BrowserAction:
    action: str  # click, type, navigate, extract, wait, scroll, hover, screenshot
    selector: Optional[str] = None
    url: Optional[str] = None
    text: Optional[str] = None
    timeout_ms: int = 30000
    params: Dict[str, Any] = field(default_factory=dict)
    fallback: Optional["BrowserAction"] = None
    verify: Optional[Callable[[Any], Awaitable[bool]]] = None
```

## BrowserStrategy

```python
class BrowserStrategy(Enum):
    API_DIRECT = "api_direct"
    PLAYWRIGHT_DOM = "playwright_dom"
    CDP_LOW_LEVEL = "cdp_low_level"
    ACCESSIBILITY_TREE = "a11y_tree"
    VISION_GROUNDING = "vision"
    COMPUTER_USE = "computer_use"
```

## Core Methods

### `initialize()`
Initializes browser pool.

### `execute(action: BrowserAction) -> StrategyResult`
Executes action with automatic strategy fallback.

```python
result = await engine.execute(BrowserAction(
    action="navigate",
    url="https://example.com"
))
```

### Convenience Methods

```python
# Navigate
result = await engine.navigate("https://example.com", wait_until="networkidle")

# Click
result = await engine.click("button.submit", button="left", clicks=1)

# Type
result = await engine.type("input[name='q']", "search query", delay=50)

# Extract
result = await engine.extract("article.content", attribute="textContent")

# Wait
result = await engine.wait(".results", state="visible", timeout_ms=5000)

# Scroll
result = await engine.scroll(selector=".container", direction="down", amount=500)

# Hover
result = await engine.hover(".dropdown-menu")

# Screenshot
result = await engine.screenshot(full_page=True)

# Accessibility tree
result = await engine.get_accessibility_tree()
```

## StrategyResult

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

## Browser Pool

```python
class BrowserPool:
    def __init__(self, config: BrowserConfig, max_browsers=3, max_contexts_per_browser=10):
        ...
    
    async def initialize(self):
        # Pre-warm browsers
    
    async def get_page(self) -> tuple[Page, BrowserContext, Browser]:
        # Get page from pool
    
    async def release_page(self, page: Page, context: BrowserContext, browser: Browser):
        # Return page to pool
    
    async def get_cdp_session(self, page: Page) -> CDPSession:
        # Get CDP session for low-level control
    
    async def close(self):
        # Close all browsers and contexts
```

## Strategies

### Playwright DOMStrategy
- Standard Playwright actions
- Deterministic selectors
- Best for standard web interactions

### CDPStrategy
- Chrome DevTools Protocol
- Shadow DOM, iframe piercing
- Network interception
- Performance metrics

### AccessibilityTreeStrategy
- Semantic element matching
- Role/label/name based queries
- Form filling via a11y tree
- Accessibility auditing

### VisionGroundingStrategy
- Screenshot + VLM
- Fallback when other strategies fail
- Visual element detection

## Selector Healing

```python
class SelectorHealer:
    async def heal(self, page: Page, selector: str) -> Optional[str]:
        # Try cached alternatives
        # Try accessibility-based lookup
        # Try text-based lookup
        # Try visual grounding
```

## Evidence Collection

Each action produces verifiable evidence:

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

## Factory Functions

```python
# Browser Engine
engine = await create_browser_engine(
    headless=True,
    max_browsers=3,
    enable_vision=True,
    vision_model=vlm_model,
)

# Browser Pool
pool = BrowserPool(config, max_browsers=3, max_contexts_per_browser=10)
await pool.initialize()
page, context, browser = await pool.get_page()
await pool.release_page(page, context, browser)

# Browser Config
config = BrowserConfig(
    headless=True,
    executable_path="/usr/bin/chromium",
    viewport={"width": 1280, "height": 720},
)
```

## Error Handling

```python
try:
    result = await engine.execute(action)
except BrowserError as e:
    # Handle browser-specific errors
except StrategyExhausted:
    # All strategies failed
except ElementNotFound:
    # Element not found
except TimeoutError:
    # Operation timed out
```

## Best Practices

1. **Reuse pages** - Return pages to pool
2. **Set appropriate timeouts** - Avoid infinite waits
3. **Use strategy hints** - Guide strategy selection
4. **Collect evidence** - Enable for debugging
5. **Handle timeouts** - Set appropriate timeouts
6. **Clean up** - Close engine on shutdown

## Example: Complete Workflow

```python
async def scrape_product_data(url: str):
    engine = await create_browser_engine(headless=True)
    
    try:
        # Navigate
        await engine.navigate(url, wait_until="networkidle")
        
        # Extract product data
        result = await engine.extract(
            selector=".product-info",
            attribute="textContent"
        )
        
        # Click add to cart
        await engine.click("button.add-to-cart")
        
        # Wait for cart update
        await engine.wait(".cart-count", state="visible")
        
        # Screenshot for evidence
        screenshot = await engine.screenshot(full_page=True)
        
        return {
            "data": result.output,
            "screenshot": screenshot
        }
    finally:
        await engine.close()
```