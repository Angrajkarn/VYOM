import json
import shutil
from html.parser import HTMLParser

from playwright.async_api import async_playwright

from .core import Tool, patterns, register


class Titles(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = []
        self.tag = None

    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "h3"):
            self.tag = tag
            self.values.append("")

    def handle_data(self, text):
        if self.tag:
            self.values[-1] += text

    def handle_endtag(self, tag):
        if tag == self.tag:
            self.tag = None


def verify(source, out):
    parser = Titles()
    parser.feed(source)
    expected = [" ".join(v.split()) for v in parser.values]
    return bool(expected) and json.loads(out) == expected


async def inspect_html(source):
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            executable_path=shutil.which("chromium"),
            chromium_sandbox=True,
            args=["--disable-background-networking"],
        )
        try:
            ctx = await browser.new_context(
                java_script_enabled=False, service_workers="block", offline=True
            )
            await ctx.route("**/*", lambda route: route.abort())
            page = await ctx.new_page()
            await page.set_content(
                "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; base-uri 'none'; form-action 'none'\">"
                + source,
                timeout=5000,
            )
            values = await page.locator("h1,h2,h3").all_text_contents()
            return json.dumps(
                [" ".join(v.split()) for v in values], ensure_ascii=False, indent=2
            )
        finally:
            await browser.close()


register("html", Tool(inspect_html, verify, "browser"))
patterns["html"] = "html|browser"
