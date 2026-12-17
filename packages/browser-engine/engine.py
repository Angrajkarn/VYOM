"""VYOM Hybrid Browser Engine - Auto-selects fastest reliable strategy per action."""

from __future__ import annotations

import asyncio
import json
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, Awaitable
from playwright.async_api import Page, BrowserContext, CDPSession

from packages.shared.types import ToolResult, StepStatus, ToolPermission
from packages.shared.contracts import VerificationRequest, VerificationResponse
from .pool import BrowserPool, BrowserConfig
from .strategies import (
    BaseStrategy,
    PlaywrightDOMStrategy,
    CDPStrategy,
    AccessibilityTreeStrategy,
    VisionGroundingStrategy,
)


class BrowserStrategy(Enum):
    """Execution strategy priority order (fastest first)."""
    API_DIRECT = "api_direct"           # Authorized API (fastest)
    PLAYWRIGHT_DOM = "playwright_dom"   # Deterministic DOM actions
    CDP_LOW_LEVEL = "cdp_low_level"     # Chrome DevTools Protocol
    ACCESSIBILITY_TREE = "a11y_tree"    # Semantic element matching
    VISION_GROUNDING = "vision"         # Screenshot + VLM
    COMPUTER_USE = "computer_use"       # OS-level fallback


@dataclass
class BrowserAction:
    """Single browser action to execute."""
    action: str  # click, type, navigate, extract, wait, scroll, hover
    selector: Optional[str] = None
    url: Optional[str] = None
    text: Optional[str] = None
    timeout_ms: int = 30000
    params: Dict[str, Any] = field(default_factory=dict)
    fallback: Optional["BrowserAction"] = None
    verify: Optional[Callable[[Any], Awaitable[bool]]] = None


@dataclass
class StrategyResult:
    """Result from a strategy execution."""
    success: bool
    output: Any = None
    error: Optional[str] = None
    duration_ms: float = 0
    strategy: BrowserStrategy = BrowserStrategy.PLAYWRIGHT_DOM
    evidence: Dict[str, Any] = field(default_factory=dict)


class BaseStrategy(ABC):
    """Abstract base class for browser strategies."""

    def __init__(self, engine: "HybridBrowserEngine"):
        self.engine = engine

    @property
    @abstractmethod
    def strategy(self) -> BrowserStrategy:
        pass

    @abstractmethod
    async def execute(self, page: Page, action: BrowserAction) -> StrategyResult:
        pass

    @abstractmethod
    def can_handle(self, action: BrowserAction) -> bool:
        pass


class HybridBrowserEngine:
    """Hybrid browser engine with automatic strategy selection."""

    def __init__(
        self,
        pool: Optional[BrowserPool] = None,
        config: Optional[BrowserConfig] = None,
        enable_vision: bool = False,
        vision_model: Optional[Any] = None,
    ):
        self.pool = pool
        self.config = config or BrowserConfig()
        self.enable_vision = enable_vision
        self.vision_model = vision_model

        # Initialize strategies in priority order
        self._strategies: List[BaseStrategy] = []

        # Element cache for self-healing
        self._element_cache: Dict[str, Dict[str, Any]] = {}
        self._selector_cache: Dict[str, str] = {}

    async def initialize(self):
        """Initialize the engine and browser pool."""
        if self.pool is None:
            self.pool = BrowserPool(self.config)
        await self.pool.initialize()

        # Initialize strategies
        self._strategies = [
            PlaywrightDOMStrategy(self),
            CDPStrategy(self),
            AccessibilityTreeStrategy(self),
        ]

        if self.enable_vision:
            self._strategies.append(VisionGroundingStrategy(self))

    async def execute(self, action: BrowserAction) -> StrategyResult:
        """Execute action with automatic strategy fallback."""
        page, context, browser = await self.pool.get_page()

        try:
            return await self._execute_with_fallback(page, context, action)
        finally:
            await self.pool.release_page(page, context, browser)

    async def _execute_with_fallback(
        self,
        page: Page,
        context: BrowserContext,
        action: BrowserAction
    ) -> StrategyResult:
        """Try strategies in order until one succeeds."""
        last_error = None

        for strategy in self._strategies:
            if not strategy.can_handle(action):
                continue

            start = time.perf_counter()
            try:
                result = await strategy.execute(page, action)
                result.duration_ms = (time.perf_counter() - start) * 1000

                if result.success:
                    # Cache successful selector
                    if action.selector:
                        self._cache_selector(action.selector, strategy.strategy)
                    return result

                last_error = result.error

            except Exception as e:
                last_error = str(e)
                continue

        # All strategies failed
        return StrategyResult(
            success=False,
            error=f"All strategies failed. Last error: {last_error}",
            strategy=BrowserStrategy.PLAYWRIGHT_DOM,
        )

    def _cache_selector(self, selector: str, strategy: BrowserStrategy):
        """Cache successful selector for self-healing."""
        self._selector_cache[selector] = selector
        if selector not in self._element_cache:
            self._element_cache[selector] = {}
        self._element_cache[selector]["last_strategy"] = strategy
        self._element_cache[selector]["last_success"] = time.time()

    async def heal_selector(self, page: Page, selector: str) -> Optional[str]:
        """Attempt to heal a broken selector."""
        # Try cached alternative selectors
        cached = self._element_cache.get(selector, {})
        alternatives = cached.get("alternatives", [])

        for alt in alternatives:
            try:
                await page.wait_for_selector(alt, timeout=1000)
                return alt
            except Exception:
                continue

        # Try accessibility-based lookup
        try:
            elements = await page.locator(selector).all()
            if elements:
                return selector
        except Exception:
            pass

        return None

    async def navigate(self, url: str, wait_until: str = "networkidle") -> StrategyResult:
        """Navigate to URL."""
        action = BrowserAction(action="navigate", url=url, params={"wait_until": wait_until})
        return await self.execute(action)

    async def click(self, selector: str, **kwargs) -> StrategyResult:
        """Click element."""
        action = BrowserAction(action="click", selector=selector, params=kwargs)
        return await self.execute(action)

    async def type(self, selector: str, text: str, **kwargs) -> StrategyResult:
        """Type text into element."""
        action = BrowserAction(action="type", selector=selector, text=text, params=kwargs)
        return await self.execute(action)

    async def extract(self, selector: str, attribute: Optional[str] = None) -> StrategyResult:
        """Extract text or attribute from element."""
        action = BrowserAction(
            action="extract",
            selector=selector,
            params={"attribute": attribute}
        )
        return await self.execute(action)

    async def wait(self, selector: str, state: str = "visible", timeout_ms: int = 30000) -> StrategyResult:
        """Wait for element state."""
        action = BrowserAction(
            action="wait",
            selector=selector,
            timeout_ms=timeout_ms,
            params={"state": state}
        )
        return await self.execute(action)

    async def scroll(self, selector: Optional[str] = None, **kwargs) -> StrategyResult:
        """Scroll page or element."""
        action = BrowserAction(action="scroll", selector=selector, params=kwargs)
        return await self.execute(action)

    async def screenshot(self, full_page: bool = False) -> StrategyResult:
        """Take screenshot."""
        page, context, browser = await self.pool.get_page()
        try:
            start = time.perf_counter()
            image = await page.screenshot(full_page=full_page, type="png")
            return StrategyResult(
                success=True,
                output=image,
                duration_ms=(time.perf_counter() - start) * 1000,
            )
        finally:
            await self.pool.release_page(page, context, browser)

    async def get_accessibility_tree(self) -> StrategyResult:
        """Get accessibility tree for current page."""
        page, context, browser = await self.pool.get_page()
        try:
            cdp = await context.new_cdp_session(page)
            tree = await cdp.send("Accessibility.getFullAXTree")
            return StrategyResult(success=True, output=tree)
        except Exception as e:
            return StrategyResult(success=False, error=str(e))
        finally:
            await self.pool.release_page(page, context, browser)

    async def close(self):
        """Close the engine and pool."""
        if self.pool:
            await self.pool.close()


async def create_browser_engine(
    headless: bool = True,
    max_browsers: int = 3,
    enable_vision: bool = False,
) -> HybridBrowserEngine:
    """Factory function to create browser engine."""
    config = BrowserConfig(headless=headless)
    pool = BrowserPool(config, max_browsers=max_browsers)
    engine = HybridBrowserEngine(pool=pool, enable_vision=enable_vision)
    await engine.initialize()
    return engine