"""SEO Agent: generates structured title, meta_description, tags, and slug."""

import re
from typing import Any
from langchain_core.messages import HumanMessage, SystemMessage
from src.agents.prompts import SEO_SYSTEM_PROMPT
from src.config import get_llm
from src.state import ContentState, SEOMetadata


def _sanitize_slug(raw_slug: str, fallback_topic: str) -> str:
    candidate = raw_slug.strip().lower() or fallback_topic.strip().lower()
    candidate = re.sub(r"[^a-z0-9]+", "-", candidate).strip("-")
    return candidate or "blog-post"


def seo_node(state: ContentState) -> dict[str, Any]:
    """Generate SEO metadata from the edited blog post using structured output."""
    llm = get_llm(temperature=0.2).with_structured_output(SEOMetadata)
    edited_post = state.get("edited_post", state.get("draft", ""))

    user_prompt = (
        f"Topic: {state['topic']}\n\n"
        f"Edited Blog Post:\n{edited_post}"
    )

    result: SEOMetadata = llm.invoke(
        [
            SystemMessage(content=SEO_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ]
    )

    slug = _sanitize_slug(result.slug, state["topic"])
    return {
        "seo_metadata": {
            "title": result.title.strip(),
            "meta_description": result.meta_description.strip(),
            "tags": [t.strip().lower() for t in result.tags if t.strip()],
            "slug": slug,
        }
    }
