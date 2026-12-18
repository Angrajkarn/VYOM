"""Platform-specific screen capture backends."""

from __future__ import annotations

import asyncio
import base64
import io
import logging
import platform
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class ScreenConfig:
    """Screen capture configuration."""
    format: str = "png"  # png, jpeg
    quality: int = 90  # for jpeg
    scale: float = 1.0  # DPI scaling


class BaseScreenCapture(ABC):
    """Abstract base for screen capture."""

    @abstractmethod
    async def initialize(self) -> bool:
        pass

    @abstractmethod
    async def capture(self, region: Optional[Tuple[int, int, int, int]] = None) -> bytes:
        """Capture screen. region = (x, y, width, height) or None for full screen."""
        pass

    @abstractmethod
    async def capture_element(self, bounds: Dict[str, int]) -> bytes:
        """Capture specific element by bounds {x, y, width, height}."""
        pass

    @abstractmethod
    async def get_screen_size(self) -> Tuple[int, int]:
        pass

    @abstractmethod
    async def shutdown(self):
        pass


class LinuxScreen:
    """Linux screen capture using various backends."""

    def __init__(self, config: Optional[ScreenConfig] = None):
        self.config = config or ScreenConfig()
        self._initialized = False
        self._backends: Dict[str, bool] = {
            "gnome-screenshot": False,
            "grim": False,
            "scrot": False,
            "xdg-desktop-portal": False,
            "mss": False,
            "pillow": False,
        }
        self._preferred_backend: Optional[str] = None

    async def initialize(self) -> bool:
        if self._initialized:
            return True

        # Check available backends in order of preference
        backends_to_check = [
            ("mss", self._check_mss),
            ("pillow", self._check_pillow),
            ("gnome-screenshot", self._check_gnome_screenshot),
            ("grim", self._check_grim),
            ("scrot", self._check_scrot),
            ("xdg-desktop-portal", self._check_xdg_portal),
        ]

        for name, check_fn in backends_to_check:
            try:
                if await check_fn():
                    self._backends[name] = True
                    if self._preferred_backend is None:
                        self._preferred_backend = name
                        logger.info(f"Screen capture backend selected: {name}")
            except Exception as e:
                logger.warning(f"Backend {name} check failed: {e}")

        if not self._preferred_backend:
            logger.error("No screen capture backend available")
            return False

        self._initialized = True
        return True

    async def _check_mss(self) -> bool:
        try:
            import mss
            return True
        except ImportError:
            return False

    async def _check_pillow(self) -> bool:
        try:
            from PIL import ImageGrab
            return True
        except ImportError:
            return False

    async def _check_gnome_screenshot(self) -> bool:
        try:
            result = await asyncio.create_subprocess_exec(
                "which", "gnome-screenshot",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await result.communicate()
            return result.returncode == 0
        except Exception:
            return False

    async def _check_grim(self) -> bool:
        try:
            result = await asyncio.create_subprocess_exec(
                "which", "grim",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await result.communicate()
            return result.returncode == 0
        except Exception:
            return False

    async def _check_scrot(self) -> bool:
        try:
            result = await asyncio.create_subprocess_exec(
                "which", "scrot",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await result.communicate()
            return result.returncode == 0
        except Exception:
            return False

    async def _check_xdg_portal(self) -> bool:
        try:
            result = await asyncio.create_subprocess_exec(
                "which", "xdg-desktop-portal",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await result.communicate()
            return result.returncode == 0
        except Exception:
            return False

    async def capture(self, region: Optional[Tuple[int, int, int, int]] = None) -> bytes:
        if not self._initialized:
            await self.initialize()

        if not self._initialized:
            raise RuntimeError("Screen capture not initialized")

        backend = self._preferred_backend
        if backend == "mss":
            return await self._capture_mss(region)
        elif backend == "pillow":
            return await self._capture_pillow(region)
        elif backend == "gnome-screenshot":
            return await self._capture_gnome_screenshot(region)
        elif backend == "grim":
            return await self._capture_grim(region)
        elif backend == "scrot":
            return await self._capture_scrot(region)
        elif backend == "xdg-desktop-portal":
            return await self._capture_xdg_portal(region)

        raise RuntimeError("No screen capture backend available")

    async def _capture_mss(self, region: Optional[Tuple[int, int, int, int]]) -> bytes:
        import mss
        import io

        with mss.mss() as sct:
            if region:
                x, y, w, h = region
                monitor = {"left": x, "top": y, "width": w, "height": h}
            else:
                monitor = sct.monitors[0]  # Full screen

            screenshot = sct.grab(monitor)
            img = mss.tools.to_png(screenshot.rgb, screenshot.size)
            return img

    async def _capture_pillow(self, region: Optional[Tuple[int, int, int, int]]) -> bytes:
        from PIL import ImageGrab
        import io

        if region:
            x, y, w, h = region
            bbox = (x, y, x + w, y + h)
            img = ImageGrab.grab(bbox=bbox)
        else:
            img = ImageGrab.grab()

        buf = io.BytesIO()
        if self.config.format == "jpeg":
            img.save(buf, format="JPEG", quality=self.config.quality)
        else:
            img.save(buf, format="PNG")
        return buf.getvalue()

    async def _capture_gnome_screenshot(self, region: Optional[Tuple[int, int, int, int]]) -> bytes:
        import tempfile
        import os

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            temp_path = f.name

        try:
            cmd = ["gnome-screenshot", "-f", temp_path]
            if region:
                x, y, w, h = region
                cmd.extend(["-a", f"{x},{y},{w},{h}"])

            result = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await result.communicate()

            if result.returncode == 0 and os.path.exists(temp_path):
                with open(temp_path, "rb") as f:
                    data = f.read()
                os.unlink(temp_path)
                return data

            raise RuntimeError("gnome-screenshot failed")
        finally:
            if os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except:
                    pass

    async def _capture_grim(self, region: Optional[Tuple[int, int, int, int]]) -> bytes:
        import tempfile
        import os

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            temp_path = f.name

        try:
            cmd = ["grim", temp_path]
            if region:
                x, y, w, h = region
                cmd.extend(["-g", f"{x},{y} {w}x{h}"])

            result = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await result.communicate()

            if result.returncode == 0 and os.path.exists(temp_path):
                with open(temp_path, "rb") as f:
                    data = f.read()
                os.unlink(temp_path)
                return data

            raise RuntimeError("grim failed")
        finally:
            if os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except:
                    pass

    async def _capture_scrot(self, region: Optional[Tuple[int, int, int, int]]) -> bytes:
        import tempfile
        import os

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            temp_path = f.name

        try:
            cmd = ["scrot", temp_path]
            if region:
                x, y, w, h = region
                cmd.extend(["-a", f"{x},{y},{w},{h}"])

            result = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await result.communicate()

            if result.returncode == 0 and os.path.exists(temp_path):
                with open(temp_path, "rb") as f:
                    data = f.read()
                os.unlink(temp_path)
                return data

            raise RuntimeError("scrot failed")
        finally:
            if os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except:
                    pass

    async def _capture_xdg_portal(self, region: Optional[Tuple[int, int, int, int]]) -> bytes:
        # xdg-desktop-portal capture would require D-Bus interaction
        # This is a placeholder - full implementation requires D-Bus
        raise NotImplementedError("xdg-desktop-portal capture not implemented")

    async def capture_element(self, bounds: Dict[str, int]) -> bytes:
        return await self.capture((
            bounds.get("x", 0),
            bounds.get("y", 0),
            bounds.get("width", 0),
            bounds.get("height", 0),
        ))

    async def get_screen_size(self) -> Tuple[int, int]:
        if not self._initialized:
            await self.initialize()

        if self._preferred_backend == "mss":
            import mss
            with mss.mss() as sct:
                monitor = sct.monitors[0]
                return (monitor["width"], monitor["height"])
        elif self._preferred_backend == "pillow":
            from PIL import ImageGrab
            img = ImageGrab.grab()
            return img.size

        # Fallback
        return (1920, 1080)

    async def shutdown(self):
        self._initialized = False


class WindowsScreen:
    """Windows screen capture using mss/PIL/Windows.Graphics.Capture."""

    def __init__(self, config: Optional[ScreenConfig] = None):
        self.config = config or ScreenConfig()
        self._initialized = False
        self._backends: Dict[str, bool] = {"mss": False, "pillow": False, "windows.graphics.capture": False}
        self._preferred_backend: Optional[str] = None

    async def initialize(self) -> bool:
        if self._initialized:
            return True

        # Check backends
        try:
            import mss
            self._backends["mss"] = True
            self._preferred_backend = "mss"
        except ImportError:
            pass

        try:
            from PIL import ImageGrab
            self._backends["pillow"] = True
            if not self._preferred_backend:
                self._preferred_backend = "pillow"
        except ImportError:
            pass

        if not self._preferred_backend:
            logger.error("No Windows screen capture backend available. Install mss or pillow.")
            return False

        self._initialized = True
        return True

    async def capture(self, region: Optional[Tuple[int, int, int, int]] = None) -> bytes:
        if not self._initialized:
            await self.initialize()

        backend = self._preferred_backend
        if backend == "mss":
            return await self._capture_mss(region)
        elif backend == "pillow":
            return await self._capture_pillow(region)
        raise RuntimeError("No screen capture backend available")

    async def _capture_mss(self, region: Optional[Tuple[int, int, int, int]]) -> bytes:
        import mss
        import io

        with mss.mss() as sct:
            if region:
                x, y, w, h = region
                monitor = {"left": x, "top": y, "width": w, "height": h}
            else:
                monitor = sct.monitors[0]

            screenshot = sct.grab(monitor)
            return mss.tools.to_png(screenshot.rgb, screenshot.size)

    async def _capture_pillow(self, region: Optional[Tuple[int, int, int, int]]) -> bytes:
        from PIL import ImageGrab
        import io

        if region:
            x, y, w, h = region
            bbox = (x, y, x + w, y + h)
            img = ImageGrab.grab(bbox=bbox)
        else:
            img = ImageGrab.grab()

        buf = io.BytesIO()
        if self.config.format == "jpeg":
            img.save(buf, format="JPEG", quality=self.config.quality)
        else:
            img.save(buf, format="PNG")
        return buf.getvalue()

    async def capture_element(self, bounds: Dict[str, int]) -> bytes:
        return await self.capture((
            bounds.get("x", 0),
            bounds.get("y", 0),
            bounds.get("width", 0),
            bounds.get("height", 0),
        ))

    async def get_screen_size(self) -> Tuple[int, int]:
        if not self._initialized:
            await self.initialize()

        if self._preferred_backend == "mss":
            import mss
            with mss.mss() as sct:
                monitor = sct.monitors[0]
                return (monitor["width"], monitor["height"])
        elif self._preferred_backend == "pillow":
            from PIL import ImageGrab
            img = ImageGrab.grab()
            return img.size

        return (1920, 1080)

    async def shutdown(self):
        self._initialized = False


class MacScreen:
    """macOS screen capture using screencapture/CoreGraphics."""

    def __init__(self, config: Optional[ScreenConfig] = None):
        self.config = config or ScreenConfig()
        self._initialized = False
        self._screencapture_available = False

    async def initialize(self) -> bool:
        if self._initialized:
            return True

        try:
            result = await asyncio.create_subprocess_exec(
                "which", "screencapture",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await result.communicate()
            if result.returncode == 0:
                self._screencapture_available = True
                logger.info("screencapture available for macOS")
        except Exception:
            pass

        if not self._screencapture_available:
            logger.error("screencapture not available on macOS")
            return False

        self._initialized = True
        return True

    async def capture(self, region: Optional[Tuple[int, int, int, int]] = None) -> bytes:
        if not self._initialized:
            await self.initialize()

        import tempfile
        import os

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            temp_path = f.name

        try:
            cmd = ["screencapture", "-x", temp_path]  # -x = no sound
            if region:
                x, y, w, h = region
                cmd.extend(["-R", f"{x},{y},{w},{h}"])

            result = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await result.communicate()

            if result.returncode == 0 and os.path.exists(temp_path):
                with open(temp_path, "rb") as f:
                    data = f.read()
                os.unlink(temp_path)
                return data

            raise RuntimeError("screencapture failed")
        finally:
            if os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except:
                    pass

    async def capture_element(self, bounds: Dict[str, int]) -> bytes:
        return await self.capture((
            bounds.get("x", 0),
            bounds.get("y", 0),
            bounds.get("width", 0),
            bounds.get("height", 0),
        ))

    async def get_screen_size(self) -> Tuple[int, int]:
        # Use system_profiler or defaults
        try:
            result = await asyncio.create_subprocess_exec(
                "system_profiler", "SPDisplaysDataType", "-json",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await result.communicate()
            import json
            data = json.loads(stdout)
            for display in data.get("SPDisplaysDataType", []):
                if "spdisplays_main" in display and display["spdisplays_main"] == "spdisplays_yes":
                    resolution = display.get("spdisplays_resolution", "")
                    if "x" in resolution:
                        w, h = map(int, resolution.split(" x "))
                        return (w, h)
        except Exception:
            pass

        return (1920, 1080)

    async def shutdown(self):
        self._initialized = False


async def create_screen_capture(config: Optional[ScreenConfig] = None) -> BaseScreenCapture:
    """Factory function to create platform-appropriate screen capture."""
    system = platform.system().lower()

    if system == "linux":
        return LinuxScreen(config)
    elif system == "windows":
        return WindowsScreen(config)
    elif system == "darwin":
        return MacScreen(config)
    else:
        raise RuntimeError(f"Unsupported platform: {system}")