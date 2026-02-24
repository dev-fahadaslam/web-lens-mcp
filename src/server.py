from __future__ import annotations

import ssl
import sys
import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

ssl._create_default_https_context = ssl._create_unverified_context
sys.path.insert(0, os.path.dirname(__file__))

from fastmcp import FastMCP
from playwright.async_api import async_playwright, Browser, Playwright

from tools.smart_scrape import register_smart_scrape
from tools.playwright_tools import register_playwright_tools
from tools.structured import register_structured_tools

_playwright: Playwright | None = None
_browser: Browser | None = None


@asynccontextmanager
async def lifespan(app: FastMCP) -> AsyncIterator[dict]:
    global _playwright, _browser
    _playwright = await async_playwright().start()
    _browser = await _playwright.chromium.launch(headless=True)
    try:
        yield {"browser": _browser}
    finally:
        await _browser.close()
        await _playwright.stop()


def get_browser() -> Browser:
    if _browser is None:
        raise RuntimeError("Browser not initialised")
    return _browser


mcp = FastMCP(
    name="web-lens",
    instructions="Scrape pages, take screenshots, and extract tables from any website.",
    lifespan=lifespan,
)

register_smart_scrape(mcp, get_browser)
register_playwright_tools(mcp, get_browser)
register_structured_tools(mcp)

if __name__ == "__main__":
    mcp.run()
