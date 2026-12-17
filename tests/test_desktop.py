import asyncio
import os

import pytest

from packages.desktop import render, verify


@pytest.mark.skipif(os.getenv("VYOM_DESKTOP") != "1", reason="optional virtual desktop")
def test_virtual_desktop():
    value = "VYOM receipt\nTwo lines — approved preview"
    result = asyncio.run(render(value))
    assert verify(value, result) and not verify("altered", result)
