from __future__ import annotations

from typing import Callable

from fastmcp import FastMCP
from fastmcp.utilities.types import Image
from playwright.async_api import Browser

_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def register_playwright_tools(mcp: FastMCP, get_browser: Callable[[], Browser]) -> None:

    @mcp.tool()
    async def screenshot_page(url: str) -> Image:
        """
        Take a screenshot of any webpage and return it as an inline image.

        Args:
            url: Page URL to screenshot.
        """
        context = await get_browser().new_context(viewport={"width": 1280, "height": 800}, user_agent=_UA)
        try:
            page = await context.new_page()
            await page.goto(url, timeout=30000, wait_until="networkidle")
            return Image(data=await page.screenshot(full_page=True, type="png"), format="png")
        finally:
            await context.close()
