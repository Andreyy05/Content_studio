"""Writer agent: drafts or revises the blog post strictly from research_corpus."""

from typing import Any
from langchain_core.messages import HumanMessage, SystemMessage
from src.agents.prompts import WRITER_REVISION_SYSTEM_PROMPT, WRITER_SYSTEM_PROMPT
from src.config import format_research_corpus, get_llm, extract_text
from src.state import ContentState


def writer_node(state: ContentState) -> dict[str, Any]:
    """Draft the blog post or revise it based on Fact-checker review_notes."""
    llm = get_llm()
    corpus_text = format_research_corpus(state.get("research_corpus", []))
    review_notes = state.get("review_notes", "").strip()
    existing_draft = state.get("draft", "").strip()
    revision_count = state.get("revision_count", 0)
    is_revision = bool(existing_draft and review_notes and state.get("is_fact_checked") is False)

    if is_revision:
        system_prompt = WRITER_REVISION_SYSTEM_PROMPT
        user_prompt = (
            f"Topic: {state['topic']}\n"
            f"Target Audience: {state.get('target_audience', 'tech-savvy professionals')}\n"
            f"Target Length: {state.get('target_length', '1000-1200 words')}\n\n"
            f"Fact-checker Review Notes (FIX ALL OF THESE):\n{review_notes}\n\n"
            f"Current Draft:\n{existing_draft}\n\n"
            f"Research Corpus:\n{corpus_text}"
        )
        next_revision_count = revision_count + 1
    else:
        system_prompt = WRITER_SYSTEM_PROMPT
        user_prompt = (
            f"Topic: {state['topic']}\n"
            f"Target Audience: {state.get('target_audience', 'tech-savvy professionals')}\n"
            f"Target Length: {state.get('target_length', '1000-1200 words')}\n\n"
            f"Outline:\n{state.get('outline', '')}\n\n"
            f"Research Corpus:\n{corpus_text}"
        )
        next_revision_count = revision_count

    response = llm.invoke(
        [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
    )
    return {
        "draft": extract_text(response.content),
        "revision_count": next_revision_count,
    }
