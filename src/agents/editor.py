"""Editor agent: polishes style, flow, audience fit, and length while keeping citations."""

from typing import Any
from langchain_core.messages import HumanMessage, SystemMessage
from src.agents.prompts import EDITOR_SYSTEM_PROMPT
from src.config import get_llm, extract_text
from src.state import ContentState


def editor_node(state: ContentState) -> dict[str, Any]:
    """Polish the verified draft (or revise edited_post on human_feedback)."""
    llm = get_llm()
    human_feedback = state.get("human_feedback", "").strip()
    source_text = (
        state.get("edited_post", "").strip()
        if human_feedback and state.get("edited_post")
        else state.get("draft", "").strip()
    )

    feedback_block = (
        f"\n\nHuman Reviewer Feedback (MUST ADDRESS):\n{human_feedback}"
        if human_feedback
        else ""
    )

    user_prompt = (
        f"Target Audience: {state.get('target_audience', 'tech-savvy professionals')}\n"
        f"Target Length: {state.get('target_length', '1000-1200 words')}\n"
        f"{feedback_block}\n\n"
        f"Article to Polish:\n{source_text}"
    )

    response = llm.invoke(
        [
            SystemMessage(content=EDITOR_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ]
    )
    return {
        "edited_post": extract_text(response.content),
        "human_feedback": "",
    }
