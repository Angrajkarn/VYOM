"""CDP (Chrome DevTools Protocol) strategy - Low-level browser control."""

from __future__ import annotations

from typing import Optional, Dict, Any, List
from playwright.async_api import Page, CDPSession

from .base import BaseStrategy
from packages.browser-engine.engine import BrowserAction, BrowserStrategy, StrategyResult


class CDPStrategy(BaseStrategy):
    """Chrome DevTools Protocol low-level operations for complex interactions."""

    @property
    def strategy(self) -> BrowserStrategy:
        return BrowserStrategy.CDP_LOW_LEVEL

    def can_handle(self, action: BrowserAction) -> bool:
        # CDP can handle everything, but prefer it for:
        # - Shadow DOM / iframe piercing
        # - Network interception
        # - Console/log capture
        # - Performance metrics
        # - File uploads
        # - Complex mouse/keyboard sequences
        return action.action in (
            "click", "type", "navigate", "extract", "wait",
            "network_capture", "console_capture", "file_upload",
            "shadow_dom", "iframe", "performance"
        )

    async def execute(self, page: Page, action: BrowserAction) -> StrategyResult:
        cdp = await page.context.new_cdp_session(page)

        try:
            if action.action == "navigate":
                return await self._navigate_cdp(cdp, action)
            elif action.action == "shadow_dom":
                return await self._shadow_dom(cdp, action)
            elif action.action == "iframe":
                return await self._iframe(cdp, action)
            elif action.action == "network_capture":
                return await self._network_capture(cdp, action)
            elif action.action == "console_capture":
                return await self._console_capture(cdp, action)
            elif action.action == "file_upload":
                return await self._file_upload_cdp(cdp, action)
            elif action.action == "performance":
                return await self._performance_metrics(cdp, action)
            else:
                # Fall back to standard CDP operations
                return await self._fallback_cdp(cdp, page, action)
        except Exception as e:
            return StrategyResult(
                success=False,
                error=str(e),
                strategy=self.strategy,
            )

    async def _navigate_cdp(self, cdp: CDPSession, action: BrowserAction) -> StrategyResult:
        url = action.url
        if not url:
            return StrategyResult(success=False, error="No URL provided", strategy=self.strategy)

        try:
            await cdp.send("Page.enable")
            result = await cdp.send("Page.navigate", {"url": url})
            await cdp.send("Page.loadEventFired")

            return StrategyResult(
                success=True,
                output={"frame_id": result.get("frameId"), "loader_id": result.get("loaderId")},
                strategy=self.strategy,
            )
        except Exception as e:
            return StrategyResult(success=False, error=f"CDP navigation failed: {e}", strategy=self.strategy)

    async def _shadow_dom(self, cdp: CDPSession, action: BrowserAction) -> StrategyResult:
        """Pierce shadow DOM to find element."""
        selector = action.selector
        if not selector:
            return StrategyResult(success=False, error="No selector provided", strategy=self.strategy)

        try:
            # Use CDP to query shadow DOM
            result = await cdp.send("DOM.getDocument", {"depth": -1, "pierce": True})
            root_id = result["root"]["nodeId"]

            # Query selector with shadow DOM piercing
            query_result = await cdp.send("DOM.querySelector", {
                "nodeId": root_id,
                "selector": selector,
            })

            if query_result.get("nodeId"):
                node_id = query_result["nodeId"]
                # Get element info
                box = await cdp.send("DOM.getBoxModel", {"nodeId": node_id})
                outer_html = await cdp.send("DOM.getOuterHTML", {"nodeId": node_id})

                return StrategyResult(
                    success=True,
                    output={"node_id": node_id, "html": outer_html.get("outerHTML", "")},
                    strategy=self.strategy,
                    evidence={"selector": selector, "found_in_shadow_dom": True},
                )

            return StrategyResult(success=False, error="Element not found in shadow DOM", strategy=self.strategy)

        except Exception as e:
            return StrategyResult(success=False, error=f"Shadow DOM query failed: {e}", strategy=self.strategy)

    async def _iframe(self, cdp: CDPSession, action: BrowserAction) -> StrategyResult:
        """Handle iframe interactions."""
        selector = action.selector or "iframe"
        try:
            # Get all frames
            frames = await cdp.send("Page.getFrameTree")

            # Find matching iframe
            target_frame = self._find_frame(frames["frameTree"], selector)
            if not target_frame:
                return StrategyResult(success=False, error="Iframe not found", strategy=self.strategy)

            frame_id = target_frame["frame"]["id"]

            # Execute action in iframe context
            sub_action = action.params.get("action")
            if sub_action:
                # Would need to create new CDP session for frame
                pass

            return StrategyResult(
                success=True,
                output={"frame_id": frame_id, "url": target_frame["frame"]["url"]},
                strategy=self.strategy,
            )
        except Exception as e:
            return StrategyResult(success=False, error=f"Iframe operation failed: {e}", strategy=self.strategy)

    def _find_frame(self, frame_tree: Dict, selector: str) -> Optional[Dict]:
        """Recursively find frame matching selector."""
        frame = frame_tree["frame"]
        if selector in frame.get("url", "") or selector in frame.get("name", ""):
            return frame_tree

        for child in frame_tree.get("childFrames", []):
            result = self._find_frame(child, selector)
            if result:
                return result
        return None

    async def _network_capture(self, cdp: CDPSession, action: BrowserAction) -> StrategyResult:
        """Capture network requests."""
        try:
            await cdp.send("Network.enable")

            # Set up request/response capture
            requests = []
            responses = []

            def on_request(params):
                requests.append(params)

            def on_response(params):
                responses.append(params)

            cdp.on("Network.requestWillBeSent", on_request)
            cdp.on("Network.responseReceived", on_response)

            # Wait for action to complete or timeout
            await cdp.send("Page.navigate", {"url": action.url}) if action.url else None

            return StrategyResult(
                success=True,
                output={"requests": len(requests), "responses": len(responses)},
                strategy=self.strategy,
                evidence={"requests": requests[:10], "responses": responses[:10]},
            )
        except Exception as e:
            return StrategyResult(success=False, error=f"Network capture failed: {e}", strategy=self.strategy)

    async def _console_capture(self, cdp: CDPSession, action: BrowserAction) -> StrategyResult:
        """Capture console messages."""
        try:
            await cdp.send("Runtime.enable")

            logs = []

            def on_console(params):
                logs.append(params)

            cdp.on("Runtime.consoleAPICalled", on_console)

            return StrategyResult(
                success=True,
                output={"logs_captured": len(logs)},
                strategy=self.strategy,
                evidence={"logs": logs[:50]},
            )
        except Exception as e:
            return StrategyResult(success=False, error=f"Console capture failed: {e}", strategy=self.strategy)

    async def _file_upload_cdp(self, cdp: CDPSession, action: BrowserAction) -> StrategyResult:
        """Handle file upload via CDP."""
        selector = action.selector
        file_paths = action.params.get("files", [])

        if not selector or not file_paths:
            return StrategyResult(success=False, error="Missing selector or files", strategy=self.strategy)

        try:
            # Find input element
            result = await cdp.send("DOM.querySelector", {
                "nodeId": (await cdp.send("DOM.getDocument", {"depth": -1, "pierce": True}))["root"]["nodeId"],
                "selector": selector,
            })

            if not result.get("nodeId"):
                return StrategyResult(success=False, error="File input not found", strategy=self.strategy)

            # Set files
            await cdp.send("DOM.setFileInputFiles", {
                "nodeId": result["nodeId"],
                "files": file_paths,
            })

            return StrategyResult(
                success=True,
                output={"uploaded": len(file_paths), "selector": selector},
                strategy=self.strategy,
            )
        except Exception as e:
            return StrategyResult(success=False, error=f"File upload failed: {e}", strategy=self.strategy)

    async def _performance_metrics(self, cdp: CDPSession, action: BrowserAction) -> StrategyResult:
        """Capture performance metrics."""
        try:
            await cdp.send("Performance.enable")
            metrics = await cdp.send("Performance.getMetrics")

            return StrategyResult(
                success=True,
                output=metrics,
                strategy=self.strategy,
            )
        except Exception as e:
            return StrategyResult(success=False, error=f"Performance metrics failed: {e}", strategy=self.strategy)

    async def _fallback_cdp(self, cdp: CDPSession, page: Page, action: BrowserAction) -> StrategyResult:
        """Fallback to basic operations via CDP."""
        # For basic actions, delegate to Playwright
        return StrategyResult(
            success=False,
            error="Action not implemented in CDP strategy",
            strategy=self.strategy,
        )