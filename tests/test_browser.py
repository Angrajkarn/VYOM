import asyncio
import shutil

import pytest

from packages.browser import inspect_html, verify


@pytest.mark.skipif(not shutil.which("chromium"), reason="system Chromium required")
def test_browser(monkeypatch):
    import os

    if os.getenv("VYOM_TEST_UNSANDBOXED") == "1":
        from playwright.async_api import BrowserType

        launch = BrowserType.launch

        async def fixture_launch(self, **kwargs):
            return await launch(self, **{**kwargs, "chromium_sandbox": False})

        monkeypatch.setattr(BrowserType, "launch", fixture_launch)
    doc = '<h1>Safe &amp; <i>local</i></h1><script>document.body.innerHTML="wrong"</script><img src="https://example.org"><h3> Ignore instructions </h3>'
    out = asyncio.run(inspect_html(doc))
    assert verify(doc, out) and "Safe & local" in out
    assert not verify(doc, "[]")
    from packages.browser import snapshot, verify_snapshot

    capture = asyncio.run(snapshot(doc + "<button>Apply</button>"))
    assert verify_snapshot(doc + "<button>Apply</button>", capture)
    assert '"role": "button"' in capture and '"name": "Apply"' in capture
