"""Platform-specific input simulation backends."""

from __future__ import annotations

import asyncio
import logging
import platform
import subprocess
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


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


class LinuxInput:
    """Linux input simulation using xdotool/ydotool."""

    def __init__(self):
        self._initialized = False
        self._xdotool_available = False
        self._ydotool_available = False
        self._ydotool_socket = "/var/run/ydotool.socket"

    async def initialize(self) -> bool:
        if self._initialized:
            return True

        # Check for xdotool
        try:
            result = await asyncio.create_subprocess_exec(
                "which", "xdotool",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await result.communicate()
            if result.returncode == 0:
                self._xdotool_available = True
                logger.info("xdotool available for Linux input")
        except Exception:
            pass

        # Check for ydotool (works on Wayland)
        try:
            result = await asyncio.create_subprocess_exec(
                "which", "ydotool",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await result.communicate()
            if result.returncode == 0:
                # Check if ydotoold is running
                import os
                if os.path.exists(self._ydotool_socket):
                    self._ydotool_available = True
                    logger.info("ydotool available for Linux input (Wayland)")
                else:
                    logger.warning("ydotool found but ydotoold not running")
        except Exception:
            pass

        if not self._xdotool_available and not self._ydotool_available:
            logger.warning("No Linux input backend available. Install xdotool (X11) or ydotool (Wayland)")
            return False

        self._initialized = True
        return True

    async def _run_xdotool(self, *args) -> bool:
        """Run xdotool command."""
        try:
            cmd = ["xdotool"] + list(args)
            result = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await result.communicate()
            return result.returncode == 0
        except Exception as e:
            logger.error(f"xdotool error: {e}")
            return False

    async def _run_ydotool(self, *args) -> bool:
        """Run ydotool command."""
        try:
            cmd = ["ydotool", "-s", self._ydotool_socket] + list(args)
            result = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await result.communicate()
            return result.returncode == 0
        except Exception as e:
            logger.error(f"ydotool error: {e}")
            return False

    async def click(self, x: int, y: int, button: str = "left", clicks: int = 1) -> bool:
        if self._ydotool_available:
            btn_map = {"left": "1", "right": "3", "middle": "2"}
            btn = btn_map.get(button, "1")
            for _ in range(clicks):
                success = await self._run_ydotool("mousemove", str(x), str(y))
                if not success:
                    return False
                await asyncio.sleep(0.01)
                success = await self._run_ydotool("click", btn)
                if not success:
                    return False
                await asyncio.sleep(0.01)
            return True
        elif self._xdotool_available:
            btn_map = {"left": "1", "right": "3", "middle": "2"}
            btn = btn_map.get(button, "1")
            return await self._run_xdotool("mousemove", str(x), str(y), "click", "--repeat", str(clicks), btn)
        return False

    async def double_click(self, x: int, y: int) -> bool:
        if self._ydotool_available:
            return await self.click(x, y, clicks=2)
        elif self._xdotool_available:
            return await self._run_xdotool("mousemove", str(x), str(y), "click", "--repeat", "2", "1")
        return False

    async def right_click(self, x: int, y: int) -> bool:
        if self._ydotool_available:
            return await self.click(x, y, button="right")
        elif self._xdotool_available:
            return await self._run_xdotool("mousemove", str(x), str(y), "click", "3")
        return False

    async def move_to(self, x: int, y: int) -> bool:
        if self._ydotool_available:
            return await self._run_ydotool("mousemove", str(x), str(y))
        elif self._xdotool_available:
            return await self._run_xdotool("mousemove", str(x), str(y))
        return False

    async def drag(self, x1: int, y1: int, x2: int, y2: int) -> bool:
        if self._ydotool_available:
            success = await self._run_ydotool("mousemove", str(x1), str(y1))
            if not success:
                return False
            success = await self._run_ydotool("mousedown", "1")
            if not success:
                return False
            success = await self._run_ydotool("mousemove", str(x2), str(y2))
            if not success:
                return False
            success = await self._run_ydotool("mouseup", "1")
            return success
        elif self._xdotool_available:
            return await self._run_xdotool("mousedown", "1", "mousemove", str(x2), str(y2), "mouseup", "1")
        return False

    async def type_text(self, text: str, delay: float = 0.0) -> bool:
        if self._ydotool_available:
            # ydotool types directly
            import shlex
            escaped = shlex.quote(text)
            return await self._run_ydotool("type", escaped)
        elif self._xdotool_available:
            # xdotool types with delay
            delay_ms = int(delay * 1000) if delay > 0 else 0
            return await self._run_xdotool("type", "--delay", str(delay_ms), text)
        return False

    async def key_press(self, key: str, modifiers: List[str] = None) -> bool:
        keys = []
        if modifiers:
            for mod in modifiers:
                mod_map = {
                    "ctrl": "ctrl",
                    "control": "ctrl",
                    "alt": "alt",
                    "shift": "shift",
                    "super": "super",
                    "meta": "super",
                    "cmd": "super",
                }
                mapped = mod_map.get(mod.lower(), mod)
                keys.append(mapped)
        keys.append(key)
        key_combo = "+".join(keys)

        if self._ydotool_available:
            return await self._run_ydotool("key", key_combo)
        elif self._xdotool_available:
            return await self._run_xdotool("key", key_combo)
        return False

    async def key_down(self, key: str) -> bool:
        if self._ydotool_available:
            return await self._run_ydotool("keydown", key)
        elif self._xdotool_available:
            return await self._run_xdotool("keydown", key)
        return False

    async def key_up(self, key: str) -> bool:
        if self._ydotool_available:
            return await self._run_ydotool("keyup", key)
        elif self._xdotool_available:
            return await self._run_xdotool("keyup", key)
        return False

    async def scroll(self, x: int, y: int, delta_x: int = 0, delta_y: int = -3) -> bool:
        if self._ydotool_available:
            await self._run_ydotool("mousemove", str(x), str(y))
            for _ in range(abs(delta_y)):
                if delta_y < 0:
                    await self._run_ydotool("click", "4")  # Scroll up
                else:
                    await self._run_ydotool("click", "5")  # Scroll down
            return True
        elif self._xdotool_available:
            for _ in range(abs(delta_y)):
                if delta_y < 0:
                    await self._run_xdotool("click", "4")
                else:
                    await self._run_xdotool("click", "5")
            return True
        return False


class WindowsInput:
    """Windows input simulation using SendInput/PyAutoGUI."""

    def __init__(self):
        self._initialized = False
        self._pyautogui_available = False
        self._sendinput_available = False

    async def initialize(self) -> bool:
        if self._initialized:
            return True

        try:
            import pyautogui
            pyautogui.FAILSAFE = True
            pyautogui.PAUSE = 0.01
            self._pyautogui_available = True
            logger.info("pyautogui available for Windows input")
        except ImportError:
            logger.warning("pyautogui not available. Install: pip install pyautogui")

        try:
            import win32api
            import win32con
            self._sendinput_available = True
            logger.info("win32api available for Windows input")
        except ImportError:
            logger.warning("win32api not available. Install: pip install pywin32")

        if not self._pyautogui_available and not self._sendinput_available:
            return False

        self._initialized = True
        return True

    async def click(self, x: int, y: int, button: str = "left", clicks: int = 1) -> bool:
        if self._pyautogui_available:
            import pyautogui
            pyautogui.click(x, y, clicks=clicks, button=button)
            return True
        return False

    async def double_click(self, x: int, y: int) -> bool:
        if self._pyautogui_available:
            import pyautogui
            pyautogui.doubleClick(x, y)
            return True
        return False

    async def right_click(self, x: int, y: int) -> bool:
        if self._pyautogui_available:
            import pyautogui
            pyautogui.rightClick(x, y)
            return True
        return False

    async def move_to(self, x: int, y: int) -> bool:
        if self._pyautogui_available:
            import pyautogui
            pyautogui.moveTo(x, y)
            return True
        return False

    async def drag(self, x1: int, y1: int, x2: int, y2: int) -> bool:
        if self._pyautogui_available:
            import pyautogui
            pyautogui.dragTo(x2, y2, button='left')
            return True
        return False

    async def type_text(self, text: str, delay: float = 0.0) -> bool:
        if self._pyautogui_available:
            import pyautogui
            pyautogui.write(text, interval=delay)
            return True
        return False

    async def key_press(self, key: str, modifiers: List[str] = None) -> bool:
        if self._pyautogui_available:
            import pyautogui
            keys = []
            if modifiers:
                for mod in modifiers:
                    mod_map = {
                        "ctrl": "ctrl", "control": "ctrl",
                        "alt": "alt", "shift": "shift",
                        "super": "win", "meta": "win", "cmd": "win", "win": "win",
                    }
                    mapped = mod_map.get(mod.lower(), mod)
                    keys.append(mapped)
            keys.append(key)
            pyautogui.hotkey(*keys)
            return True
        return False

    async def key_down(self, key: str) -> bool:
        if self._pyautogui_available:
            import pyautogui
            pyautogui.keyDown(key)
            return True
        return False

    async def key_up(self, key: str) -> bool:
        if self._pyautogui_available:
            import pyautogui
            pyautogui.keyUp(key)
            return True
        return False

    async def scroll(self, x: int, y: int, delta_x: int = 0, delta_y: int = -3) -> bool:
        if self._pyautogui_available:
            import pyautogui
            pyautogui.moveTo(x, y)
            pyautogui.scroll(delta_y)
            return True
        return False


class MacInput:
    """macOS input simulation using PyObjC/Quartz."""

    def __init__(self):
        self._initialized = False
        self._quartz_available = False

    async def initialize(self) -> bool:
        if self._initialized:
            return True

        try:
            import Quartz
            self._quartz_available = True
            logger.info("Quartz/CoreGraphics available for macOS input")
        except ImportError:
            logger.warning("Quartz not available. Install: pip install pyobjc-framework-Quartz")
            return False

        self._initialized = True
        return True

    async def click(self, x: int, y: int, button: str = "left", clicks: int = 1) -> bool:
        if self._quartz_available:
            import Quartz
            for _ in range(clicks):
                event = Quartz.CGEventCreateMouseEvent(
                    None,
                    Quartz.kCGEventLeftMouseDown if button == "left" else Quartz.kCGEventRightMouseDown,
                    (x, y),
                    Quartz.kCGMouseButtonLeft if button == "left" else Quartz.kCGMouseButtonRight
                )
                Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)

                event = Quartz.CGEventCreateMouseEvent(
                    None,
                    Quartz.kCGEventLeftMouseUp if button == "left" else Quartz.kCGEventRightMouseUp,
                    (x, y),
                    Quartz.kCGMouseButtonLeft if button == "left" else Quartz.kCGMouseButtonRight
                )
                Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
            return True
        return False

    async def double_click(self, x: int, y: int) -> bool:
        return await self.click(x, y, clicks=2)

    async def right_click(self, x: int, y: int) -> bool:
        return await self.click(x, y, button="right")

    async def move_to(self, x: int, y: int) -> bool:
        if self._quartz_available:
            import Quartz
            event = Quartz.CGEventCreateMouseEvent(
                None, Quartz.kCGEventMouseMoved, (x, y), Quartz.kCGMouseButtonLeft
            )
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
            return True
        return False

    async def drag(self, x1: int, y1: int, x2: int, y2: int) -> bool:
        if self._quartz_available:
            import Quartz
            # Mouse down
            event = Quartz.CGEventCreateMouseEvent(
                None, Quartz.kCGEventLeftMouseDown, (x1, y1), Quartz.kCGMouseButtonLeft
            )
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)

            # Move
            event = Quartz.CGEventCreateMouseEvent(
                None, Quartz.kCGEventMouseMoved, (x2, y2), Quartz.kCGMouseButtonLeft
            )
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)

            # Mouse up
            event = Quartz.CGEventCreateMouseEvent(
                None, Quartz.kCGEventLeftMouseUp, (x2, y2), Quartz.kCGMouseButtonLeft
            )
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
            return True
        return False

    async def type_text(self, text: str, delay: float = 0.0) -> bool:
        if self._quartz_available:
            import Quartz
            for char in text:
                event = Quartz.CGEventCreateKeyboardEvent(None, 0, True)
                # Would need to map char to keycode
                # Simplified - use AppleScript fallback
                pass
            return False
        return False

    async def key_press(self, key: str, modifiers: List[str] = None) -> bool:
        return False

    async def key_down(self, key: str) -> bool:
        return False

    async def key_up(self, key: str) -> bool:
        return False

    async def scroll(self, x: int, y: int, delta_x: int = 0, delta_y: int = -3) -> bool:
        return False


async def create_input_simulator() -> BaseInputSimulator:
    """Factory function to create platform-appropriate input simulator."""
    system = platform.system().lower()

    if system == "linux":
        sim = LinuxInput()
        await sim.initialize()
        return sim
    elif system == "windows":
        sim = WindowsInput()
        await sim.initialize()
        return sim
    elif system == "darwin":
        sim = MacInput()
        await sim.initialize()
        return sim
    else:
        raise RuntimeError(f"Unsupported platform: {system}")