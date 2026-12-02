"""Researcher agent: gathers 5-8 structured web sources with Tavily or DuckDuckGo fallback."""

import os
from typing import Any
from src.state import ContentState, SourceItem


def _has_tavily_key() -> bool:
    key = os.getenv("TAVILY_API_KEY", "").strip()
    return bool(key) and key != "your_tavily_api_key_here"


def _search_tavily(topic: str, max_results: int = 7) -> list[SourceItem]:
    from langchain_tavily import TavilySearch

    tool = TavilySearch(max_results=max_results, topic="general")
    raw: Any = tool.invoke({"query": topic})

    results = raw.get("results", []) if isinstance(raw, dict) else raw
    sources: list[SourceItem] = []
    for item in results or []:
        url = str(item.get("url", "")).strip()
        if not url:
            continue
        sources.append(
            SourceItem(
                title=str(item.get("title", "Untitled Source")).strip(),
                url=url,
                content=str(item.get("content", item.get("snippet", ""))).strip(),
            )
        )
    return sources


def _search_duckduckgo(topic: str, max_results: int = 7) -> list[SourceItem]:
    from duckduckgo_search import DDGS

    sources: list[SourceItem] = []
    with DDGS() as ddgs:
        for item in ddgs.text(topic, max_results=max_results):
            url = str(item.get("href", "")).strip()
            if not url:
                continue
            sources.append(
                SourceItem(
                    title=str(item.get("title", "Untitled Source")).strip(),
                    url=url,
                    content=str(item.get("body", "")).strip(),
                )
            )
    return sources


def researcher_node(state: ContentState) -> dict[str, Any]:
    """Gather 5-8 reliable sources on the topic and store them in research_corpus."""
    topic = state["topic"]
    sources: list[SourceItem] = []

    if _has_tavily_key():
        try:
            sources = _search_tavily(topic, max_results=7)
        except Exception:
            sources = []

    if len(sources) < 5:
        try:
            ddg_sources = _search_duckduckgo(topic, max_results=8)
            seen_urls = {s["url"] for s in sources}
            for src in ddg_sources:
                if src["url"] not in seen_urls:
                    sources.append(src)
                    seen_urls.add(src["url"])
        except Exception:
            pass

    return {"research_corpus": sources[:8]}
