from __future__ import annotations

from typing import Any

import httpx
from bs4 import BeautifulSoup
from fastmcp import FastMCP

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


async def _fetch_html(url: str) -> str:
    async with httpx.AsyncClient(follow_redirects=True, timeout=30, verify=False) as client:
        resp = await client.get(url, headers=_HEADERS)
        return resp.text


def _parse_table(table_tag) -> dict[str, Any]:
    headers: list[str] = []
    rows: list[Any] = []

    thead = table_tag.find("thead")
    if thead:
        headers = [c.get_text(strip=True) for c in thead.find_all(["th", "td"])]

    for tr in (table_tag.find("tbody") or table_tag).find_all("tr"):
        cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
        if not cells or cells == headers:
            continue
        rows.append(dict(zip(headers, cells)) if headers and len(cells) == len(headers) else cells)

    return {"headers": headers, "rows": rows, "row_count": len(rows)}


def register_structured_tools(mcp: FastMCP) -> None:

    @mcp.tool()
    async def extract_tables(url: str) -> dict[str, Any]:
        """
        Find all tables on a webpage and return them as clean JSON rows.
        Great for Wikipedia tables, comparison pages, and data listings.

        Args:
            url: Page URL to extract tables from.

        Returns:
            dict with: url, table_count, tables
        """
        html = await _fetch_html(url)
        soup = BeautifulSoup(html, "lxml")

        tables = []
        for i, table in enumerate(soup.find_all("table")):
            parsed = _parse_table(table)
            if parsed["row_count"] >= 1:
                caption = table.find("caption")
                parsed["caption"] = caption.get_text(strip=True) if caption else ""
                parsed["table_index"] = i
                tables.append(parsed)

        return {"url": url, "table_count": len(tables), "tables": tables}
