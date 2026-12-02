"""Fact-checker agent: verifies every claim in the draft against research_corpus."""

from typing import Any
from langchain_core.messages import HumanMessage, SystemMessage
from src.agents.prompts import FACT_CHECKER_SYSTEM_PROMPT
from src.config import format_research_corpus, get_llm
from src.state import ContentState, FactCheckResult


def fact_checker_node(state: ContentState) -> dict[str, Any]:
    """Verify draft claims against research_corpus using structured output."""
    llm = get_llm(temperature=0.0).with_structured_output(FactCheckResult)
    corpus_text = format_research_corpus(state.get("research_corpus", []))

    user_prompt = (
        f"Topic: {state['topic']}\n\n"
        f"Draft to Verify:\n{state.get('draft', '')}\n\n"
        f"Research Corpus:\n{corpus_text}"
    )

    result: FactCheckResult = llm.invoke(
        [
            SystemMessage(content=FACT_CHECKER_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ]
    )
    return {
        "is_fact_checked": result.is_fact_checked,
        "review_notes": result.review_notes.strip(),
    }
