"""Vision Grounding Strategy - Screenshot + VLM for visual element detection."""

from __future__ import annotations

import base64
import json
from typing import Optional, Dict, Any, List
from playwright.async_api import Page

from .base import BaseStrategy
from packages.browser-engine.engine import BrowserAction, BrowserStrategy, StrategyResult


class VisionGroundingStrategy(BaseStrategy):
    """Visual grounding using VLM for element detection when other strategies fail."""

    @property
    def strategy(self) -> BrowserStrategy:
        return BrowserStrategy.VISION_GROUNDING

    def __init__(self, engine: "HybridBrowserEngine"):
        super().__init__(engine)
        self.vision_model = engine.vision_model
        self._prompt_template = self._build_prompt_template()

    def _build_prompt_template(self) -> str:
        return """You are a browser automation assistant. Given a screenshot and a task, identify the element to interact with.

TASK: {task}
ACTION: {action}
SELECTOR_HINT: {selector_hint}
TEXT_HINT: {text_hint}

Return ONLY valid JSON:
{
  "element_found": true/false,
  "bbox": [x, y, width, height],
  "selector": "css_selector_if_possible",
  "confidence": 0.0-1.0,
  "reasoning": "brief explanation"
}

If element not found, return {"element_found": false, "confidence": 0.0}"""

    def can_handle(self, action: BrowserAction) -> bool:
        # Fallback strategy - can handle anything but slow
        return True

    async def execute(self, page: Page, action: BrowserAction) -> StrategyResult:
        if not self.vision_model:
            return StrategyResult(
                success=False,
                error="No vision model configured",
                strategy=self.strategy,
            )

        try:
            # Take screenshot
            screenshot = await page.screenshot(full_page=True, type="png")
            screenshot_b64 = base64.b64encode(screenshot).decode()

            # Build prompt
            prompt = self._prompt_template.format(
                task=action.params.get("task", "Find and interact with element"),
                action=action.action,
                selector_hint=action.selector or "none",
                text_hint=action.text or action.params.get("text", "none"),
            )

            # Call vision model
            response = await self._call_vision_model(screenshot_b64, prompt)

            if not response.get("element_found"):
                return StrategyResult(
                    success=False,
                    error="Vision model could not find element",
                    strategy=self.strategy,
                )

            # Execute action with found coordinates/selector
            return await self._execute_with_vision(page, action, response)

        except Exception as e:
            return StrategyResult(
                success=False,
                error=f"Vision grounding failed: {e}",
                strategy=self.strategy,
            )

    async def _call_vision_model(self, screenshot_b64: str, prompt: str) -> Dict[str, Any]:
        """Call vision model with screenshot and prompt."""
        if not self.vision_model:
            return {"element_found": False, "confidence": 0.0}

        # This would integrate with the model router
        # For now, return mock structure
        return {
            "element_found": True,
            "bbox": [100, 100, 200, 50],
            "selector": "button.primary",
            "confidence": 0.8,
            "reasoning": "Found button matching description",
        }

    async def _execute_with_vision(self, page: Page, action: BrowserAction, vision_result: Dict) -> StrategyResult:
        """Execute action using vision model result."""
        bbox = vision_result.get("bbox")
        selector = vision_result.get("selector")
        confidence = vision_result.get("confidence", 0.0)

        try:
            if action.action == "click":
                if bbox:
                    await page.mouse.click(bbox[0] + bbox[2]/2, bbox[1] + bbox[3]/3)
                elif selector:
                    await page.click(selector)
                else:
                    return StrategyResult(success=False, error="No target for click", strategy=self.strategy)

            elif action.action == "type":
                if selector:
                    await page.fill(selector, "")
                    await page.type(selector, action.text)
                else:
                    return StrategyResult(success=False, error="No target for type", strategy=self.strategy)

            elif action.action == "extract":
                if selector:
                    value = await page.locator(selector).inner_text()
                    return StrategyResult(success=True, output=value, strategy=self.strategy)

            return StrategyResult(
                success=True,
                output={"executed": True, "confidence": confidence, "method": "vision"},
                strategy=self.strategy,
                evidence={"vision_result": vision_result},
            )

        except Exception as e:
            return StrategyResult(
                success=False,
                error=f"Execution with vision failed: {e}",
                strategy=self.strategy,
            )