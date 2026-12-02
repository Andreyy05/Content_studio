"""LangGraph assembly for Content Studio with Fact-checker loop and HITL interrupt."""

from typing import Any, Literal
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from src.agents import (
    editor_node,
    fact_checker_node,
    outliner_node,
    publish_node,
    researcher_node,
    seo_node,
    writer_node,
)
from src.state import ContentState

MAX_REVISIONS = 2


def route_after_fact_check(state: ContentState) -> Literal["writer", "editor"]:
    """Route back to Writer if unverified and under max revisions; otherwise to Editor."""
    is_fact_checked = state.get("is_fact_checked", False)
    revision_count = state.get("revision_count", 0)

    if not is_fact_checked and revision_count < MAX_REVISIONS:
        return "writer"
    return "editor"


def human_approval_node(
    state: ContentState,
) -> Command[Literal["publish", "editor", "__end__"]]:
    """Pause graph execution with interrupt() for Human-in-the-loop approval."""
    payload = {
        "seo_metadata": state.get("seo_metadata", {}),
        "preview": state.get("edited_post", ""),
    }
    decision: Any = interrupt(payload)

    if isinstance(decision, dict):
        action = str(decision.get("action", "reject")).strip().lower()
        feedback = str(decision.get("feedback", "")).strip()
    else:
        action = str(decision).strip().lower()
        feedback = ""

    if action == "approve":
        return Command(goto="publish", update={"human_approved": True})

    if action == "feedback" and feedback:
        return Command(
            goto="editor",
            update={"human_approved": False, "human_feedback": feedback},
        )

    return Command(goto=END, update={"human_approved": False})


def build_graph(checkpointer: Any = None):
    """Compile and return the Content Studio LangGraph application."""
    builder = StateGraph(ContentState)

    builder.add_node("researcher", researcher_node)
    builder.add_node("outliner", outliner_node)
    builder.add_node("writer", writer_node)
    builder.add_node("fact_checker", fact_checker_node)
    builder.add_node("editor", editor_node)
    builder.add_node("seo_agent", seo_node)
    builder.add_node("human_approval", human_approval_node)
    builder.add_node("publish", publish_node)

    builder.add_edge(START, "researcher")
    builder.add_edge("researcher", "outliner")
    builder.add_edge("outliner", "writer")
    builder.add_edge("writer", "fact_checker")

    builder.add_conditional_edges(
        "fact_checker",
        route_after_fact_check,
        {"writer": "writer", "editor": "editor"},
    )

    builder.add_edge("editor", "seo_agent")
    builder.add_edge("seo_agent", "human_approval")
    builder.add_edge("publish", END)

    return builder.compile(checkpointer=checkpointer or MemorySaver())
