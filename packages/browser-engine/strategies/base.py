"""Base strategy class for browser automation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from playwright.async_api import Page

from packages.browser-engine.engine import BrowserAction, BrowserStrategy, StrategyResult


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

    async def _wait_for_element(self, page: Page, selector: str, timeout: int = 30000, state: str = "visible") -> bool:
        """Wait for element to be in specified state."""
        try:
            await page.wait_for_selector(selector, timeout=timeout, state=state)
            return True
        except Exception:
            return False

    async def _safe_click(self, page: Page, selector: str, **kwargs) -> bool:
        """Safely click an element with retry."""
        for attempt in range(3):
            try:
                await page.click(selector, **kwargs)
                return True
            except Exception:
                if attempt == 2:
                    return False
                await page.wait_for_timeout(100 * (attempt + 1))
        return False

    async def _safe_type(self, page: Page, selector: str, text: str, **kwargs) -> bool:
        """Safely type into an element with retry."""
        for attempt in range(3):
            try:
                await page.fill(selector, text, **kwargs)
                return True
            except Exception:
                if attempt == 2:
                    return False
                await page.wait_for_timeout(100 * (attempt + 1))
        return False

    async def _safe_extract(self, page: Page, selector: str, attribute: Optional[str] = None) -> Optional[str]:
        """Safely extract text or attribute from element."""
        try:
            element = page.locator(selector).first
            if attribute:
                return await element.get_attribute(attribute)
            return await element.inner_text()
        except Exception:
            return None