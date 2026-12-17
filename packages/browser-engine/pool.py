"""Persistent browser pool with connection management."""

from __future__ import annotations

import asyncio
import shutil
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from playwright.async_api import Browser, BrowserContext, Page, async_playwright, CDPSession


@dataclass
class BrowserConfig:
    """Configuration for browser instances."""
    headless: bool = True
    executable_path: Optional[str] = None
    args: List[str] = field(default_factory=lambda: [
        "--disable-background-networking",
        "--disable-background-timer-throttling",
        "--disable-breakpad",
        "--disable-client-side-phishing-detection",
        "--disable-component-extensions-with-background-pages",
        "--disable-default-apps",
        "--disable-dev-shm-usage",
        "--disable-extensions",
        "--disable-features=TranslateUI",
        "--disable-hang-monitor",
        "--disable-ipc-flooding-protection",
        "--disable-popup-blocking",
        "--disable-prompt-on-repost",
        "--disable-renderer-backgrounding",
        "--disable-sync",
        "--force-color-profile=srgb",
        "--metrics-recording-only",
        "--no-first-run",
        "--password-store=basic",
        "--use-mock-keychain",
    ])
    viewport: Dict[str, int] = field(default_factory=lambda: {"width": 1280, "height": 720})
    user_agent: Optional[str] = None
    locale: str = "en-US"
    timezone_id: str = "UTC"
    permissions: List[str] = field(default_factory=list)


class BrowserPool:
    """Manages persistent browser instances and contexts."""

    def __init__(self, config: Optional[BrowserConfig] = None, max_browsers: int = 3, max_contexts_per_browser: int = 10):
        self.config = config or BrowserConfig()
        self.max_browsers = max_browsers
        self.max_contexts_per_browser = max_contexts_per_browser

        self._playwright = None
        self._browsers: List[Browser] = []
        self._browser_semaphore = asyncio.Semaphore(max_browsers)
        self._context_pools: Dict[Browser, asyncio.Queue] = {}
        self._context_semaphores: Dict[Browser, asyncio.Semaphore] = {}
        self._initialized = False

    async def initialize(self):
        """Initialize the browser pool."""
        if self._initialized:
            return

        self._playwright = await async_playwright().start()
        executable = self.config.executable_path or shutil.which("chromium") or shutil.which("chrome")

        # Pre-warm one browser
        browser = await self._launch_browser(executable)
        self._browsers.append(browser)
        self._context_pools[browser] = asyncio.Queue(maxsize=self.max_contexts_per_browser)
        self._context_semaphores[browser] = asyncio.Semaphore(self.max_contexts_per_browser)

        # Pre-create some contexts
        for _ in range(min(3, self.max_contexts_per_browser)):
            ctx = await self._create_context(browser)
            await self._context_pools[browser].put(ctx)

        self._initialized = True

    async def _launch_browser(self, executable: Optional[str]) -> Browser:
        """Launch a new browser instance."""
        launch_options = {
            "headless": self.config.headless,
            "args": self.config.args,
        }
        if executable:
            launch_options["executable_path"] = executable

        browser = await self._playwright.chromium.launch(**launch_options)
        return browser

    async def _create_context(self, browser: Browser) -> BrowserContext:
        """Create a new browser context."""
        context = await browser.new_context(
            viewport=self.config.viewport,
            user_agent=self.config.user_agent,
            locale=self.config.locale,
            timezone_id=self.config.timezone_id,
            permissions=self.config.permissions,
            java_script_enabled=True,
            bypass_csp=True,
            ignore_https_errors=True,
        )
        return context

    async def get_page(self) -> tuple[Page, BrowserContext, Browser]:
        """Get an available page from the pool."""
        await self.initialize()

        # Find browser with available capacity
        for browser in self._browsers:
            sem = self._context_semaphores[browser]
            if not sem.locked() or sem._value > 0:
                return await self._get_page_from_browser(browser)

        # All browsers busy, wait for one
        async with self._browser_semaphore:
            # Check again after acquiring semaphore
            for browser in self._browsers:
                sem = self._context_semaphores[browser]
                if sem._value > 0:
                    return await self._get_page_from_browser(browser)

            # Need new browser
            if len(self._browsers) < self.max_browsers:
                executable = self.config.executable_path or shutil.which("chromium") or shutil.which("chrome")
                browser = await self._launch_browser(executable)
                self._browsers.append(browser)
                self._context_pools[browser] = asyncio.Queue(maxsize=self.max_contexts_per_browser)
                self._context_semaphores[browser] = asyncio.Semaphore(self.max_contexts_per_browser)
                return await self._get_page_from_browser(browser)

            # Wait for any browser to have capacity
            browser = self._browsers[0]
            return await self._get_page_from_browser(browser)

    async def _get_page_from_browser(self, browser: Browser) -> tuple[Page, BrowserContext, Browser]:
        """Get or create a page from a specific browser."""
        sem = self._context_semaphores[browser]
        await sem.acquire()

        pool = self._context_pools[browser]
        try:
            context = pool.get_nowait()
        except asyncio.QueueEmpty:
            context = await self._create_context(browser)

        page = await context.new_page()
        await page.set_viewport_size(self.config.viewport)

        return page, context, browser

    async def release_page(self, page: Page, context: BrowserContext, browser: Browser):
        """Release a page back to the pool."""
        try:
            await page.close()
        except Exception:
            pass

        # Reuse context if healthy
        try:
            if not context._closed:
                await self._context_pools[browser].put(context)
            else:
                await context.close()
        except Exception:
            pass

        self._context_semaphores[browser].release()

    async def get_cdp_session(self, page: Page) -> CDPSession:
        """Get CDP session for a page."""
        return await page.context.new_cdp_session(page)

    async def close(self):
        """Close all browsers and contexts."""
        for browser in self._browsers:
            # Close all contexts
            pool = self._context_pools.get(browser)
            if pool:
                while not pool.empty():
                    try:
                        ctx = pool.get_nowait()
                        await ctx.close()
                    except Exception:
                        pass
            await browser.close()

        if self._playwright:
            await self._playwright.stop()

        self._browsers.clear()
        self._context_pools.clear()
        self._context_semaphores.clear()
        self._initialized = False


async def create_browser_pool(
    headless: bool = True,
    max_browsers: int = 3,
    max_contexts_per_browser: int = 10,
    executable_path: Optional[str] = None,
) -> BrowserPool:
    """Factory function to create browser pool."""
    config = BrowserConfig(
        headless=headless,
        executable_path=executable_path,
    )
    return BrowserPool(config, max_browsers, max_contexts_per_browser)