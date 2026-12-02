"""Outliner agent: maps research_corpus into a structured Markdown outline."""

from typing import Any
from langchain_core.messages import HumanMessage, SystemMessage
from src.agents.prompts import OUTLINER_SYSTEM_PROMPT
from src.config import format_research_corpus, get_llm, extract_text
from src.state import ContentState


def outliner_node(state: ContentState) -> dict[str, Any]:
    """Produce a structured outline with sections and source-mapped claims."""
    llm = get_llm()
    corpus_text = format_research_corpus(state.get("research_corpus", []))

    user_prompt = (
        f"Topic: {state['topic']}\n"
        f"Target Audience: {state.get('target_audience', 'tech-savvy professionals')}\n"
        f"Target Length: {state.get('target_length', '1000-1200 words')}\n\n"
        f"Research Corpus:\n{corpus_text}"
    )

    response = llm.invoke(
        [
            SystemMessage(content=OUTLINER_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ]
    )
    return {"outline": extract_text(response.content)}
