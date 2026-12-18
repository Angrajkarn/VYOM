"""Platform-specific accessibility backends."""

from __future__ import annotations

import asyncio
import json
import logging
import platform
import subprocess
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class AccessibleElement:
    """Represents an accessible UI element."""
    role: str
    name: str
    description: str
    bounds: Dict[str, int]  # x, y, width, height
    states: List[str]
    attributes: Dict[str, Any]
    children: List["AccessibleElement"]
    path: str  # Accessibility tree path
    backend_id: str  # Backend-specific identifier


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
    async def find_element(
        self,
        selector: str,
        role: Optional[str] = None,
        name: Optional[str] = None,
    ) -> Optional[Dict]:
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


class LinuxAccessibility:
    """Linux accessibility backend using AT-SPI2 via dogtail/pyatspi."""

    def __init__(self):
        self._initialized = False
        self._dogtail_available = False
        self._pyatspi_available = False

    @property
    def name(self) -> str:
        return "linux-atspi"

    async def initialize(self) -> bool:
        if self._initialized:
            return True

        try:
            # Try importing dogtail (higher level)
            import dogtail.tree
            self._dogtail_available = True
            logger.info("dogtail available for Linux accessibility")
        except ImportError:
            logger.warning("dogtail not available, trying pyatspi")

        try:
            import gi
            gi.require_version('Atspi', '2.0')
            from gi.repository import Atspi
            Atspi.init()
            self._pyatspi_available = True
            logger.info("pyatspi available for Linux accessibility")
        except ImportError:
            logger.warning("pyatspi not available")

        if not self._dogtail_available and not self._pyatspi_available:
            logger.error("No Linux accessibility backend available. Install python3-dogtail or python3-gi with atspi2.")
            return False

        self._initialized = True
        return True

    @property
    def name(self) -> str:
        return "linux-atspi"

    async def find_element(
        self,
        selector: str,
        role: Optional[str] = None,
        name: Optional[str] = None,
    ) -> Optional[Dict]:
        if not self._initialized:
            await self.initialize()

        if not self._initialized:
            return None

        try:
            if self._dogtail_available:
                return await self._find_with_dogtail(selector, role, name)
            elif self._pyatspi_available:
                return await self._find_with_pyatspi(selector, role, name)
        except Exception as e:
            logger.error(f"Linux accessibility find_element error: {e}")
        return None

    async def _find_with_dogtail(self, selector: str, role: Optional[str], name: Optional[str]) -> Optional[Dict]:
        """Find element using dogtail."""
        import dogtail.tree

        try:
            # Parse selector - could be name, role, or XPath-like
            root = dogtail.tree.root

            # Build search criteria
            def matches(node):
                if role and getattr(node, 'roleName', '') != role:
                    return False
                if name and name.lower() not in getattr(node, 'name', '').lower():
                    return False
                if selector and selector not in (getattr(node, 'name', '') + getattr(node, 'roleName', '')):
                    return False
                return True

            def search(node):
                if matches(node):
                    return self._node_to_dict(node)
                for child in getattr(node, 'children', []):
                    result = search(child)
                    if result:
                        return result
                return None

            result = search(root)
            return result

        except Exception as e:
            logger.error(f"Dogtail find error: {e}")
        return None

    async def _find_with_pyatspi(self, selector: str, role: Optional[str], name: Optional[str]) -> Optional[Dict]:
        """Find element using pyatspi."""
        import gi
        gi.require_version('Atspi', '2.0')
        from gi.repository import Atspi

        try:
            desktop = Atspi.get_desktop(0)

            def matches(node):
                if role and node.get_role_name() != role:
                    return False
                if name and name.lower() not in (node.get_name() or '').lower():
                    return False
                if selector and selector not in (node.get_name() or '') + (node.get_role_name() or ''):
                    return False
                return True

            def search(node):
                if matches(node):
                    return self._atspi_node_to_dict(node)
                for i in range(node.get_child_count()):
                    result = search(node.ref_child(i))
                    if result:
                        return result
                return None

            result = search(desktop)
            return result

        except Exception as e:
            logger.error(f"PyATSPI find error: {e}")
        return None

    def _node_to_dict(self, node) -> Dict:
        """Convert dogtail node to dict."""
        return {
            "role": getattr(node, 'roleName', ''),
            "name": getattr(node, 'name', ''),
            "description": getattr(node, 'description', ''),
            "bounds": self._get_bounds(node),
            "states": list(getattr(node, 'states', [])),
            "attributes": {},
            "children": [],
            "path": self._get_path(node),
            "backend_id": str(id(node)),
        }

    def _atspi_node_to_dict(self, node) -> Dict:
        """Convert AT-SPI node to dict."""
        bounds = self._get_atspi_bounds(node)
        return {
            "role": node.get_role_name(),
            "name": node.get_name() or '',
            "description": '',
            "bounds": bounds,
            "states": [s.name for s in node.get_state_set()],
            "attributes": {},
            "children": [],
            "path": self._get_atspi_path(node),
            "backend_id": str(id(node)),
        }

    def _get_bounds(self, node) -> Dict[str, int]:
        try:
            x, y, w, h = node.position[0], node.position[1], node.size[0], node.size[1]
            return {"x": x, "y": y, "width": w, "height": h}
        except:
            return {"x": 0, "y": 0, "width": 0, "height": 0}

    def _get_atspi_bounds(self, node) -> Dict[str, int]:
        try:
            rect = node.get_extents(Atspi.CoordType.SCREEN)
            return {"x": rect.x, "y": rect.y, "width": rect.width, "height": rect.height}
        except:
            return {"x": 0, "y": 0, "width": 0, "height": 0}

    def _get_path(self, node) -> str:
        path = []
        current = node
        while current:
            path.insert(0, getattr(current, 'name', '') or getattr(current, 'roleName', ''))
            current = getattr(current, 'parent', None)
        return ' > '.join(path)

    def _get_atspi_path(self, node) -> str:
        path = []
        current = node
        while current:
            path.insert(0, current.get_name() or current.get_role_name())
            current = current.get_parent()
        return ' > '.join(path)

    async def click_element(self, element: Dict, button: str = "left", clicks: int = 1) -> bool:
        try:
            if self._dogtail_available:
                import dogtail.tree
                # Would need to reconstruct node from backend_id
                # For now, use coordinates
                bounds = element.get("bounds", {})
                x = bounds.get("x", 0) + bounds.get("width", 0) // 2
                y = bounds.get("y", 0) + bounds.get("height", 0) // 2
                import dogtail.rawinput
                dogtail.rawinput.click(x, y, button)
                return True
        except Exception as e:
            logger.error(f"Click error: {e}")
        return False

    async def type_text(self, element: Dict, text: str, delay: float = 0.0) -> bool:
        try:
            if self._dogtail_available:
                import dogtail.rawinput
                if delay > 0:
                    dogtail.rawinput.type(text, delay)
                else:
                    dogtail.rawinput.type(text)
                return True
        except Exception as e:
            logger.error(f"Type error: {e}")
        return False

    async def get_element_bounds(self, element: Dict) -> Optional[Dict[str, int]]:
        return element.get("bounds")

    async def get_element_text(self, element: Dict) -> str:
        return element.get("name", "")

    async def scroll(self, element: Optional[Dict], direction: str = "down", amount: int = 3) -> bool:
        try:
            if self._dogtail_available:
                import dogtail.rawinput
                if element:
                    bounds = element.get("bounds", {})
                    x = bounds.get("x", 0) + bounds.get("width", 0) // 2
                    y = bounds.get("y", 0) + bounds.get("height", 0) // 2
                    dogtail.rawinput.click(x, y)
                for _ in range(amount):
                    if direction == "down":
                        dogtail.rawinput.keyCombo("<Down>")
                    elif direction == "up":
                        dogtail.rawinput.keyCombo("<Up>")
                return True
        except Exception as e:
            logger.error(f"Scroll error: {e}")
        return False

    async def get_screen_size(self) -> tuple[int, int]:
        try:
            if self._dogtail_available:
                import dogtail.tree
                screen = dogtail.tree.root.application("gnome-shell")
                if screen:
                    return screen.size
        except:
            pass
        # Fallback
        return (1920, 1080)

    async def shutdown(self):
        self._initialized = False


class WindowsAccessibility:
    """Windows accessibility backend using UI Automation (UIA)."""

    def __init__(self):
        self._initialized = False
        self._uia_available = False

    @property
    def name(self) -> str:
        return "windows-uia"

    async def initialize(self) -> bool:
        if self._initialized:
            return True

        try:
            import comtypes
            from comtypes.client import CreateObject
            import comtypes.gen.UIAutomationClient as UIA
            self._uia_available = True
            self._UIA = UIA
            self._comtypes = comtypes
            logger.info("Windows UI Automation available")
        except ImportError:
            logger.warning("comtypes/UIA not available. Install: pip install comtypes")
            return False

        self._initialized = True
        return True

    @property
    def name(self) -> str:
        return "windows-uia"

    async def find_element(
        self,
        selector: str,
        role: Optional[str] = None,
        name: Optional[str] = None,
    ) -> Optional[Dict]:
        if not self._initialized:
            await self.initialize()
        if not self._initialized:
            return None

        # Windows UI Automation implementation would go here
        # This is a placeholder - full implementation requires comtypes and UIA
        logger.warning("Windows UI Automation find_element not fully implemented")
        return None

    async def click_element(self, element: Dict, button: str = "left", clicks: int = 1) -> bool:
        logger.warning("Windows click not implemented")
        return False

    async def type_text(self, element: Dict, text: str, delay: float = 0.0) -> bool:
        logger.warning("Windows type not implemented")
        return False

    async def get_element_bounds(self, element: Dict) -> Optional[Dict[str, int]]:
        return None

    async def get_element_text(self, element: Dict) -> str:
        return ""

    async def scroll(self, element: Optional[Dict], direction: str = "down", amount: int = 3) -> bool:
        return False

    async def get_screen_size(self) -> tuple[int, int]:
        return (1920, 1080)

    async def shutdown(self):
        self._initialized = False


class MacAccessibility:
    """macOS accessibility backend using AX API."""

    def __init__(self):
        self._initialized = False
        self._ax_available = False

    @property
    def name(self) -> str:
        return "mac-ax"

    async def initialize(self) -> bool:
        if self._initialized:
            return True

        try:
            # Try importing pyatom or accessibility
            import ApplicationServices
            self._ax_available = True
            logger.info("macOS Accessibility API available")
        except ImportError:
            logger.warning("ApplicationServices not available. macOS accessibility requires pyobjc.")
            return False

        self._initialized = True
        return True

    @property
    def name(self) -> str:
        return "mac-ax"

    async def find_element(
        self,
        selector: str,
        role: Optional[str] = None,
        name: Optional[str] = None,
    ) -> Optional[Dict]:
        if not self._initialized:
            await self.initialize()
        if not self._initialized:
            return None

        # macOS AX API implementation would go here
        logger.warning("macOS AX find_element not implemented")
        return None

    async def click_element(self, element: Dict, button: str = "left", clicks: int = 1) -> bool:
        logger.warning("macOS click not implemented")
        return False

    async def type_text(self, element: Dict, text: str, delay: float = 0.0) -> bool:
        logger.warning("macOS type not implemented")
        return False

    async def get_element_bounds(self, element: Dict) -> Optional[Dict[str, int]]:
        return None

    async def get_element_text(self, element: Dict) -> str:
        return ""

    async def scroll(self, element: Optional[Dict], direction: str = "down", amount: int = 3) -> bool:
        return False

    async def get_screen_size(self) -> tuple[int, int]:
        return (1920, 1080)

    async def shutdown(self):
        self._initialized = False


async def create_accessibility_backend() -> BaseAccessibilityBackend:
    """Factory function to create platform-appropriate accessibility backend."""
    system = platform.system().lower()

    if system == "linux":
        return LinuxAccessibility()
    elif system == "windows":
        return WindowsAccessibility()
    elif system == "darwin":
        return MacAccessibility()
    else:
        raise RuntimeError(f"Unsupported platform: {system}")