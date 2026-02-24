from __future__ import annotations

import asyncio
import sys
import os
from typing import Callable, Any

import httpx
import trafilatura
from bs4 import BeautifulSoup
from playwright.async_api import Browser
from fastmcp import FastMCP

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils.content_type import detect_page_type, PageType

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


async def _fetch_static(url: str) -> tuple[str, int]:
    async with httpx.AsyncClient(follow_redirects=True, timeout=30, verify=False) as client:
        resp = await client.get(url, headers=_HEADERS)
        return resp.text, resp.status_code


async def _fetch_playwright(url: str, browser: Browser) -> tuple[str, int]:
    context = await browser.new_context(user_agent=_HEADERS["User-Agent"])
    try:
        page = await context.new_page()
        resp = await page.goto(url, timeout=30000, wait_until="networkidle")
        return await page.content(), (resp.status if resp else 0)
    finally:
        await context.close()


def _extract_structured(html: str, url: str) -> dict:
    try:
        import extruct
        data = extruct.extract(html, base_url=url, syntaxes=["json-ld", "opengraph", "microdata"], uniform=True)
        return {k: v for k, v in data.items() if v}
    except Exception:
        return {}


def register_smart_scrape(mcp: FastMCP, get_browser: Callable[[], Browser]) -> None:

    @mcp.tool()
    async def smart_scrape(url: str, force_js_render: bool = False) -> dict[str, Any]:
        """
        Fetch any URL and extract its content intelligently.
        Auto-detects the page type and uses the best extraction method.

        Args:
            url: Page URL to scrape.
            force_js_render: Set to true for React/Next.js/Vue pages. Default false.

        Returns:
            dict with: url, status_code, page_type, title, body_text, word_count, structured_data
        """
        if force_js_render:
            html, status_code = await _fetch_playwright(url, get_browser())
        else:
            html, status_code = await _fetch_static(url)

        structured_data = await asyncio.to_thread(_extract_structured, html, url)
        page_type, confidence = detect_page_type(html, url=url, structured_data=structured_data)

        soup = BeautifulSoup(html, "lxml")
        title = soup.find("title")
        title_text = title.get_text(strip=True) if title else ""

        if page_type in (PageType.article, PageType.documentation):
            body_text = trafilatura.extract(html, url=url, include_comments=False, favor_recall=True) or ""
        else:
            body_text = ""

        if not body_text:
            for tag in soup(["script", "style", "nav", "footer", "header"]):
                tag.decompose()
            body_text = soup.get_text(separator="\n", strip=True)

        return {
            "url": url,
            "status_code": status_code,
            "page_type": page_type.value,
            "confidence": confidence,
            "title": title_text,
            "body_text": body_text,
            "word_count": len(body_text.split()),
            "structured_data": structured_data,
        }
