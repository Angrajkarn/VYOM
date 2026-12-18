"""VYOM Computer Engine - Cross-platform desktop automation."""

from .engine import ComputerEngine, ComputerAction, ComputerStrategy
from .accessibility import AccessibilityBackend, LinuxAccessibility, WindowsAccessibility, MacAccessibility
from .input import InputSimulator, LinuxInput, WindowsInput, MacInput
from .screen import ScreenCapture, LinuxScreen, WindowsScreen, MacScreen

__all__ = [
    "ComputerEngine",
    "ComputerAction",
    "ComputerStrategy",
    "AccessibilityBackend",
    "LinuxAccessibility",
    "WindowsAccessibility",
    "MacAccessibility",
    "InputSimulator",
    "LinuxInput",
    "WindowsInput",
    "MacInput",
    "ScreenCapture",
    "LinuxScreen",
    "WindowsScreen",
    "MacScreen",
]