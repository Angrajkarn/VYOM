"""Playwright DOM strategy - Deterministic DOM actions."""

from __future__ import annotations

from typing import Optional, Dict, Any
from playwright.async_api import Page

from .base import BaseStrategy
from packages.browser-engine.engine import BrowserAction, BrowserStrategy, StrategyResult


class PlaywrightDOMStrategy(BaseStrategy):
    """Deterministic Playwright DOM actions - fastest for standard interactions."""

    @property
    def strategy(self) -> BrowserStrategy:
        return BrowserStrategy.PLAYWRIGHT_DOM

    def can_handle(self, action: BrowserAction) -> bool:
        # Can handle all standard actions
        return action.action in ("click", "type", "navigate", "extract", "wait", "scroll", "hover")

    async def execute(self, page: Page, action: BrowserAction) -> StrategyResult:
        start = __import__("time").perf_counter()

        try:
            if action.action == "navigate":
                return await self._navigate(page, action)
            elif action.action == "click":
                return await self._click(page, action)
            elif action.action == "type":
                return await self._type(page, action)
            elif action.action == "extract":
                return await self._extract(page, action)
            elif action.action == "wait":
                return await self._wait(page, action)
            elif action.action == "scroll":
                return await self._scroll(page, action)
            elif action.action == "hover":
                return await self._hover(page, action)
            else:
                return StrategyResult(
                    success=False,
                    error=f"Unsupported action: {action.action}",
                    strategy=self.strategy,
                )
        except Exception as e:
            return StrategyResult(
                success=False,
                error=str(e),
                strategy=self.strategy,
            )

    async def _navigate(self, page: Page, action: BrowserAction) -> StrategyResult:
        url = action.url
        if not url:
            return StrategyResult(success=False, error="No URL provided", strategy=self.strategy)

        wait_until = action.params.get("wait_until", "networkidle")
        timeout = action.timeout_ms

        try:
            response = await page.goto(url, wait_until=wait_until, timeout=timeout)
            return StrategyResult(
                success=True,
                output={"url": page.url, "status": response.status if response else None},
                strategy=self.strategy,
                evidence={"final_url": page.url, "title": await page.title()},
            )
        except Exception as e:
            return StrategyResult(success=False, error=f"Navigation failed: {e}", strategy=self.strategy)

    async def _click(self, page: Page, action: BrowserAction) -> StrategyResult:
        selector = action.selector
        if not selector:
            return StrategyResult(success=False, error="No selector provided", strategy=self.strategy)

        # Wait for element
        await self._wait_for_element(page, selector, action.timeout_ms, "visible")

        # Get element info before click for evidence
        element = page.locator(selector).first
        bbox = await element.bounding_box()
        text = await element.inner_text()

        # Click with options
        options = {
            "button": action.params.get("button", "left"),
            "click_count": action.params.get("click_count", 1),
            "delay": action.params.get("delay", 0),
            "force": action.params.get("force", False),
            "modifiers": action.params.get("modifiers", []),
            "no_wait_after": action.params.get("no_wait_after", False),
            "position": action.params.get("position"),
        }

        await page.click(selector, **{k: v for k, v in options.items() if v is not None})

        return StrategyResult(
            success=True,
            output={"clicked": True, "selector": selector},
            strategy=self.strategy,
            evidence={"selector": selector, "text": text[:200], "bbox": bbox},
        )

    async def _type(self, page: Page, action: BrowserAction) -> StrategyResult:
        selector = action.selector
        text = action.text
        if not selector or not text:
            return StrategyResult(success=False, error="Missing selector or text", strategy=self.strategy)

        # Wait for element
        await self._wait_for_element(page, selector, action.timeout_ms, "visible")

        # Clear and type
        await page.fill(selector, "")
        await page.type(selector, text, delay=action.params.get("delay", 50))

        return StrategyResult(
            success=True,
            output={"typed": True, "selector": selector, "length": len(text)},
            strategy=self.strategy,
            evidence={"selector": selector, "text_preview": text[:100]},
        )

    async def _extract(self, page: Page, action: BrowserAction) -> StrategyResult:
        selector = action.selector
        attribute = action.params.get("attribute")

        if not selector:
            return StrategyResult(success=False, error="No selector provided", strategy=self.strategy)

        await self._wait_for_element(page, selector, action.timeout_ms, "attached")

        try:
            element = page.locator(selector).first
            if attribute:
                value = await element.get_attribute(attribute)
            else:
                value = await element.inner_text()

            return StrategyResult(
                success=True,
                output=value,
                strategy=self.strategy,
                evidence={"selector": selector, "attribute": attribute, "length": len(value) if value else 0},
            )
        except Exception as e:
            return StrategyResult(success=False, error=f"Extraction failed: {e}", strategy=self.strategy)

    async def _wait(self, page: Page, action: BrowserAction) -> StrategyResult:
        selector = action.selector
        state = action.params.get("state", "visible")
        timeout = action.timeout_ms

        if not selector:
            # Wait for network idle or timeout
            try:
                await page.wait_for_load_state("networkidle", timeout=timeout)
                return StrategyResult(success=True, output={"waited": "networkidle"}, strategy=self.strategy)
            except Exception as e:
                return StrategyResult(success=False, error=f"Wait failed: {e}", strategy=self.strategy)

        success = await self._wait_for_element(page, selector, timeout, state)
        if success:
            return StrategyResult(
                success=True,
                output={"waited": selector, "state": state},
                strategy=self.strategy,
                evidence={"selector": selector, "state": state},
            )
        return StrategyResult(success=False, error=f"Element not {state}: {selector}", strategy=self.strategy)

    async def _scroll(self, page: Page, action: BrowserAction) -> StrategyResult:
        selector = action.selector
        direction = action.params.get("direction", "down")
        amount = action.params.get("amount", 500)

        try:
            if selector:
                element = page.locator(selector).first
                if direction == "down":
                    await element.evaluate(f"el => el.scrollBy(0, {amount})")
                elif direction == "up":
                    await element.evaluate(f"el => el.scrollBy(0, -{amount})")
                elif direction == "left":
                    await element.evaluate(f"el => el.scrollBy(-{amount}, 0)")
                elif direction == "right":
                    await element.evaluate(f"el => el.scrollBy({amount}, 0)")
            else:
                if direction == "down":
                    await page.evaluate(f"window.scrollBy(0, {amount})")
                elif direction == "up":
                    await page.evaluate(f"window.scrollBy(0, -{amount})")

            return StrategyResult(
                success=True,
                output={"scrolled": direction, "amount": amount},
                strategy=self.strategy,
            )
        except Exception as e:
            return StrategyResult(success=False, error=f"Scroll failed: {e}", strategy=self.strategy)

    async def _hover(self, page: Page, action: BrowserAction) -> StrategyResult:
        selector = action.selector
        if not selector:
            return StrategyResult(success=False, error="No selector provided", strategy=self.strategy)

        await self._wait_for_element(page, selector, action.timeout_ms, "visible")
        await page.hover(selector)

        return StrategyResult(
            success=True,
            output={"hovered": True, "selector": selector},
            strategy=self.strategy,
        )