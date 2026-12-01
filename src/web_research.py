from __future__ import annotations

import asyncio
from dataclasses import dataclass


@dataclass
class ResearchResult:
    title: str
    url: str
    snippet: str


async def research_topic(topic: str, limit: int = 5) -> list[ResearchResult]:
    """Use a locally installed Playwright browser only when explicitly called."""
    if not topic.strip():
        return []
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright is not installed") from exc

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        page = await browser.new_page()
        query = topic.strip().replace(" ", "+")
        await page.goto(
            f"https://www.google.com/search?q={query}",
            wait_until="domcontentloaded",
            timeout=20_000,
        )
        items = await page.locator("h3").all()
        results: list[ResearchResult] = []
        for item in items[: max(1, limit)]:
            title = (await item.inner_text()).strip()
            link = item.locator("xpath=ancestor::a")
            url = await link.get_attribute("href") if await link.count() else ""
            if title:
                results.append(ResearchResult(title=title, url=url or "", snippet=""))
        await browser.close()
        return results
