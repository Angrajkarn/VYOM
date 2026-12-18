"""VYOM Computer Engine - Cross-platform desktop automation."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import platform
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, Awaitable
from pathlib import Path

from packages.shared.types import ToolResult, ToolPermission, StepStatus
from packages.shared.contracts import ToolSpec


class ComputerStrategy(Enum):
    """Computer automation strategy priority order."""
    ACCESSIBILITY_API = "accessibility_api"    # Native accessibility APIs (fastest)
    INPUT_SIMULATION = "input_simulation"       # Mouse/keyboard simulation
    SCREEN_CAPTURE = "screen_capture"           # Visual grounding fallback
    VISION_MODEL = "vision_model"               # VLM-based element detection


@dataclass
class ComputerAction:
    """Single computer action to execute."""
    action: str  # click, type, key, scroll, drag, screenshot, wait, find
    selector: Optional[str] = None
    text: Optional[str] = None
    key: Optional[str] = None
    coords: Optional[tuple[int, int]] = None
    button: str = "left"
    clicks: int = 1
    delay: float = 0.0
    timeout_ms: int = 30000
    params: Dict[str, Any] = field(default_factory=dict)
    fallback: Optional["ComputerAction"] = None
    verify: Optional[Callable[[Any], Awaitable[bool]]] = None


@dataclass
class StrategyResult:
    """Result from a strategy execution."""
    success: bool
    output: Any = None
    error: Optional[str] = None
    duration_ms: float = 0
    strategy: ComputerStrategy = ComputerStrategy.ACCESSIBILITY_API
    evidence: Dict[str, Any] = field(default_factory=dict)


class BaseAccessibilityBackend:
    """Abstract base for platform accessibility backends."""

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @abstractmethod
    async def initialize(self) -> bool:
        pass

    @abstractmethod
    async def find_element(self, selector: str, role: Optional[str] = None, name: Optional[str] = None) -> Optional[Dict]:
        pass

    @abstractmethod
    async def click_element(self, element: Dict, button: str = "left", clicks: int = 1) -> bool:
        pass

    @abstractmethod
    async def type_text(self, element: Dict, text: str, delay: float = 0.0) -> bool:
        pass

    @abstractmethod
    async def get_element_bounds(self, element: Dict) -> Optional[Dict[str, int]]:
        pass

    @abstractmethod
    async def get_element_text(self, element: Dict) -> str:
        pass

    @abstractmethod
    async def scroll(self, element: Optional[Dict], direction: str = "down", amount: int = 3) -> bool:
        pass

    @abstractmethod
    async def get_screen_size(self) -> tuple[int, int]:
        pass

    @abstractmethod
    async def shutdown(self):
        pass


class BaseInputSimulator:
    """Abstract base for platform input simulation."""

    @abstractmethod
    async def click(self, x: int, y: int, button: str = "left", clicks: int = 1) -> bool:
        pass

    @abstractmethod
    async def double_click(self, x: int, y: int) -> bool:
        pass

    @abstractmethod
    async def right_click(self, x: int, y: int) -> bool:
        pass

    @abstractmethod
    async def move_to(self, x: int, y: int) -> bool:
        pass

    @abstractmethod
    async def drag(self, x1: int, y1: int, x2: int, y2: int) -> bool:
        pass

    @abstractmethod
    async def type_text(self, text: str, delay: float = 0.0) -> bool:
        pass

    @abstractmethod
    async def key_press(self, key: str, modifiers: List[str] = None) -> bool:
        pass

    @abstractmethod
    async def key_down(self, key: str) -> bool:
        pass

    @abstractmethod
    async def key_up(self, key: str) -> bool:
        pass

    @abstractmethod
    async def scroll(self, x: int, y: int, delta_x: int = 0, delta_y: int = -3) -> bool:
        pass


class BaseScreenCapture:
    """Abstract base for screen capture."""

    @abstractmethod
    async def capture(self, region: Optional[tuple] = None) -> bytes:
        pass

    @abstractmethod
    async def capture_element(self, bounds: Dict[str, int]) -> bytes:
        pass

    @abstractmethod
    async def get_screen_size(self) -> tuple[int, int]:
        pass


class ComputerEngine:
    """Cross-platform computer automation engine with strategy fallback."""

    def __init__(
        self,
        accessibility_backend: Optional[BaseAccessibilityBackend] = None,
        input_simulator: Optional[BaseInputSimulator] = None,
        screen_capture: Optional[BaseScreenCapture] = None,
        vision_model: Optional[Any] = None,
    ):
        self.accessibility = accessibility_backend
        self.input = input_simulator
        self.screen = screen_capture
        self.vision_model = vision_model

        self._strategies = []
        self._element_cache: Dict[str, Any] = {}
        self._initialized = False

    async def initialize(self):
        """Initialize the engine and all backends."""
        if self._initialized:
            return

        # Detect platform and create appropriate backends
        if not self.accessibility:
            self.accessibility = await self._create_accessibility_backend()
        if not self.input:
            self.input = await self._create_input_simulator()
        if not self.screen:
            self.screen = await self._create_screen_capture()

        # Initialize all backends
        for backend in [self.accessibility, self.input, self.screen]:
            if backend and hasattr(backend, 'initialize'):
                await backend.initialize()

        # Build strategy chain
        self._strategies = [
            (ComputerStrategy.ACCESSIBILITY_API, self._execute_accessibility),
            (ComputerStrategy.INPUT_SIMULATION, self._execute_input_simulation),
            (ComputerStrategy.SCREEN_CAPTURE, self._execute_screen_capture),
            (ComputerStrategy.VISION_MODEL, self._execute_vision),
        ]

        self._initialized = True

    async def _create_accessibility_backend(self) -> BaseAccessibilityBackend:
        """Create platform-specific accessibility backend."""
        system = platform.system().lower()
        if system == "linux":
            from .accessibility import LinuxAccessibility
            return LinuxAccessibility()
        elif system == "windows":
            from .accessibility import WindowsAccessibility
            return WindowsAccessibility()
        elif system == "darwin":
            from .accessibility import MacAccessibility
            return MacAccessibility()
        else:
            raise RuntimeError(f"Unsupported platform: {system}")

    async def _create_input_simulator(self) -> BaseInputSimulator:
        """Create platform-specific input simulator."""
        system = platform.system().lower()
        if system == "linux":
            from .input import LinuxInput
            return LinuxInput()
        elif system == "windows":
            from .input import WindowsInput
            return WindowsInput()
        elif system == "darwin":
            from .input import MacInput
            return MacInput()
        else:
            raise RuntimeError(f"Unsupported platform: {system}")

    async def _create_screen_capture(self) -> BaseScreenCapture:
        """Create platform-specific screen capture."""
        system = platform.system().lower()
        if system == "linux":
            from .screen import LinuxScreen
            return LinuxScreen()
        elif system == "windows":
            from .screen import WindowsScreen
            return WindowsScreen()
        elif system == "darwin":
            from .screen import MacScreen
            return MacScreen()
        else:
            raise RuntimeError(f"Unsupported platform: {system}")

    async def execute(self, action: ComputerAction) -> ToolResult:
        """Execute action with automatic strategy fallback."""
        if not self._initialized:
            await self.initialize()

        start_time = time.perf_counter()

        for strategy, handler in self._strategies:
            if not action.can_handle(strategy):
                continue

            try:
                result = await handler(action)
                duration_ms = (time.perf_counter() - start_time) * 1000

                if result.success:
                    return ToolResult(
                        success=True,
                        output=result.output,
                        duration_ms=duration_ms,
                        metadata={"strategy": strategy.value, "evidence": result.evidence},
                    )

            except Exception as e:
                # Try next strategy
                continue

        # All strategies failed
        duration_ms = (time.perf_counter() - start_time) * 1000
        return ToolResult(
            success=False,
            error="All computer automation strategies failed",
            duration_ms=duration_ms,
            metadata={"strategies_exhausted": True},
        )

    def can_handle(self, strategy: ComputerStrategy) -> bool:
        """Check if action can be handled by strategy."""
        # All strategies can handle all actions in fallback chain
        return True

    async def _execute_accessibility(self, action: ComputerAction) -> StrategyResult:
        """Execute using native accessibility APIs."""
        if not self.accessibility:
            return StrategyResult(success=False, error="No accessibility backend", strategy=ComputerStrategy.ACCESSIBILITY_API)

        try:
            if action.action == "find":
                element = await self.accessibility.find_element(action.selector, action.params.get("role"), action.params.get("name"))
                if not element:
                    return StrategyResult(success=False, error="Element not found", strategy=ComputerStrategy.ACCESSIBILITY_API)
                return StrategyResult(success=True, output=element, strategy=ComputerStrategy.ACCESSIBILITY_API)

            elif action.action == "click":
                element = await self.accessibility.find_element(action.selector)
                if not element:
                    return StrategyResult(success=False, error="Element not found", strategy=ComputerStrategy.ACCESSIBILITY_API)
                success = await self.accessibility.click_element(element, action.button, action.clicks)
                return StrategyResult(success=success, output={"clicked": success}, strategy=ComputerStrategy.ACCESSIBILITY_API)

            elif action.action == "type":
                element = await self.accessibility.find_element(action.selector)
                if not element:
                    return StrategyResult(success=False, error="Element not found", strategy=ComputerStrategy.ACCESSIBILITY_API)
                success = await self.accessibility.type_text(element, action.text, action.delay)
                return StrategyResult(success=success, output={"typed": success}, strategy=ComputerStrategy.ACCESSIBILITY_API)

            elif action.action == "scroll":
                element = await self.accessibility.find_element(action.selector) if action.selector else None
                success = await self.accessibility.scroll(element, action.params.get("direction", "down"), action.params.get("amount", 3))
                return StrategyResult(success=success, output={"scrolled": success}, strategy=ComputerStrategy.ACCESSIBILITY_API)

            elif action.action == "get_text":
                element = await self.accessibility.find_element(action.selector)
                if not element:
                    return StrategyResult(success=False, error="Element not found", strategy=ComputerStrategy.ACCESSIBILITY_API)
                text = await self.accessibility.get_element_text(element)
                return StrategyResult(success=True, output=text, strategy=ComputerStrategy.ACCESSIBILITY_API)

            elif action.action == "get_bounds":
                element = await self.accessibility.find_element(action.selector)
                if not element:
                    return StrategyResult(success=False, error="Element not found", strategy=ComputerStrategy.ACCESSIBILITY_API)
                bounds = await self.accessibility.get_element_bounds(element)
                return StrategyResult(success=True, output=bounds, strategy=ComputerStrategy.ACCESSIBILITY_API)

            return StrategyResult(success=False, error=f"Unsupported action: {action.action}", strategy=ComputerStrategy.ACCESSIBILITY_API)

        except Exception as e:
            return StrategyResult(success=False, error=str(e), strategy=ComputerStrategy.ACCESSIBILITY_API)

    async def _execute_input_simulation(self, action: ComputerAction) -> StrategyResult:
        """Execute using low-level input simulation."""
        if not self.input:
            return StrategyResult(success=False, error="No input simulator", strategy=ComputerStrategy.INPUT_SIMULATION)

        try:
            if action.action == "click":
                if action.coords:
                    x, y = action.coords
                else:
                    # Would need to find element first
                    return StrategyResult(success=False, error="Coordinates required for input simulation", strategy=ComputerStrategy.INPUT_SIMULATION)

                if action.clicks == 2:
                    success = await self.input.double_click(action.coords[0], action.coords[1])
                elif action.button == "right":
                    success = await self.input.right_click(action.coords[0], action.coords[1])
                else:
                    success = await self.input.click(action.coords[0], action.coords[1], action.button, action.clicks)
                return StrategyResult(success=success, output={"clicked": success}, strategy=ComputerStrategy.INPUT_SIMULATION)

            elif action.action == "type":
                success = await self.input.type_text(action.text, action.delay)
                return StrategyResult(success=success, output={"typed": success}, strategy=ComputerStrategy.INPUT_SIMULATION)

            elif action.action == "key":
                success = await self.input.key_press(action.key, action.params.get("modifiers", []))
                return StrategyResult(success=success, output={"key_pressed": success}, strategy=ComputerStrategy.INPUT_SIMULATION)

            elif action.action == "drag":
                success = await self.input.drag(action.coords[0], action.coords[1], action.params.get("x2"), action.params.get("y2"))
                return StrategyResult(success=success, output={"dragged": success}, strategy=ComputerStrategy.INPUT_SIMULATION)

            elif action.action == "scroll":
                success = await self.input.scroll(action.coords[0], action.coords[1], action.params.get("delta_x", 0), action.params.get("delta_y", -3))
                return StrategyResult(success=success, output={"scrolled": success}, strategy=ComputerStrategy.INPUT_SIMULATION)

            elif action.action == "move":
                success = await self.input.move_to(action.coords[0], action.coords[1])
                return StrategyResult(success=success, output={"moved": success}, strategy=ComputerStrategy.INPUT_SIMULATION)

            return StrategyResult(success=False, error=f"Unsupported action: {action.action}", strategy=ComputerStrategy.INPUT_SIMULATION)

        except Exception as e:
            return StrategyResult(success=False, error=str(e), strategy=ComputerStrategy.INPUT_SIMULATION)

    async def _execute_screen_capture(self, action: ComputerAction) -> StrategyResult:
        """Execute using screen capture and visual analysis."""
        if not self.screen:
            return StrategyResult(success=False, error="No screen capture", strategy=ComputerStrategy.SCREEN_CAPTURE)

        try:
            if action.action == "screenshot":
                image = await self.screen.capture()
                return StrategyResult(success=True, output=image, strategy=ComputerStrategy.SCREEN_CAPTURE)

            elif action.action == "find_image":
                # Template matching or visual search
                pass

            return StrategyResult(success=False, error="Not implemented", strategy=ComputerStrategy.SCREEN_CAPTURE)

        except Exception as e:
            return StrategyResult(success=False, error=str(e), strategy=ComputerStrategy.SCREEN_CAPTURE)

    async def _execute_vision(self, action: ComputerAction) -> StrategyResult:
        """Execute using vision model (VLM)."""
        if not self.vision_model:
            return StrategyResult(success=False, error="No vision model", strategy=ComputerStrategy.VISION_MODEL)

        try:
            # Take screenshot
            screenshot = await self.screen.capture()

            # Prepare prompt
            prompt = self._build_vision_prompt(action)

            # Call vision model
            response = await self.vision_model.analyze(screenshot, prompt)

            # Parse response and execute
            # This would integrate with the vision model's output

            return StrategyResult(success=False, error="Vision model integration pending", strategy=ComputerStrategy.VISION_MODEL)

        except Exception as e:
            return StrategyResult(success=False, error=str(e), strategy=ComputerStrategy.VISION_MODEL)

    def _build_vision_prompt(self, action: ComputerAction) -> str:
        """Build prompt for vision model."""
        return f"""You are a computer automation assistant. Given a screenshot and a task, identify the element to interact with.

TASK: {action.action}
ACTION: {action.action}
SELECTOR_HINT: {action.selector or "none"}
TEXT_HINT: {action.text or action.params.get("text", "none")}

Return ONLY valid JSON:
{{
  "element_found": true/false,
  "bbox": [x, y, width, height],
  "selector": "css_selector_if_possible",
  "confidence": 0.0-1.0,
  "reasoning": "brief explanation"
}}"""


def create_computer_engine(
    vision_model: Optional[Any] = None,
) -> ComputerEngine:
    """Factory function to create computer engine."""
    return ComputerEngine(vision_model=vision_model)