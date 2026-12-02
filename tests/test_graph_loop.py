"""Unit and integration tests for Content Studio's Fact-checker -> Writer loop and HITL gate."""

from pathlib import Path
from unittest.mock import patch
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from src.graph import build_graph, route_after_fact_check
from src.state import ContentState


def test_route_after_fact_check_loops_when_unverified_and_under_limit():
    state: ContentState = {"is_fact_checked": False, "revision_count": 0}
    assert route_after_fact_check(state) == "writer"

    state_rev1: ContentState = {"is_fact_checked": False, "revision_count": 1}
    assert route_after_fact_check(state_rev1) == "writer"


def test_route_after_fact_check_stops_at_max_revisions():
    state_max: ContentState = {"is_fact_checked": False, "revision_count": 2}
    assert route_after_fact_check(state_max) == "editor"


def test_route_after_fact_check_proceeds_when_verified():
    state_ok: ContentState = {"is_fact_checked": True, "revision_count": 0}
    assert route_after_fact_check(state_ok) == "editor"


def test_full_graph_revision_loop_and_hitl_publish(tmp_path: Path):
    """Verify Researcher -> Outliner -> Writer <-> Fact-checker (loop) -> Editor -> SEO -> HITL -> Publish."""
    call_counts = {"writer": 0, "fact_checker": 0, "editor": 0}

    def mock_researcher(state: ContentState):
        return {
            "research_corpus": [
                {
                    "title": "LangGraph Docs",
                    "url": "https://langchain-ai.github.io/langgraph/",
                    "content": "LangGraph supports stateful cyclic graphs and human-in-the-loop interrupts.",
                }
            ]
        }

    def mock_outliner(state: ContentState):
        return {"outline": "# Title\n## Intro\n- Claim [LangGraph Docs](https://langchain-ai.github.io/langgraph/)"}

    def mock_writer(state: ContentState):
        call_counts["writer"] += 1
        rev = state.get("revision_count", 0)
        is_rev = bool(state.get("draft") and state.get("review_notes") and state.get("is_fact_checked") is False)
        return {
            "draft": f"Draft v{call_counts['writer']} citing [LangGraph Docs](https://langchain-ai.github.io/langgraph/).",
            "revision_count": rev + 1 if is_rev else rev,
        }

    def mock_fact_checker(state: ContentState):
        call_counts["fact_checker"] += 1
        if call_counts["fact_checker"] == 1:
            return {
                "is_fact_checked": False,
                "review_notes": "Claim 1 needs stronger citation.",
            }
        return {
            "is_fact_checked": True,
            "review_notes": "All claims verified.",
        }

    def mock_editor(state: ContentState):
        call_counts["editor"] += 1
        fb = state.get("human_feedback", "")
        suffix = f" (Applied feedback: {fb})" if fb else ""
        return {
            "edited_post": f"Polished article{suffix} [LangGraph Docs](https://langchain-ai.github.io/langgraph/).",
            "human_feedback": "",
        }

    def mock_seo(state: ContentState):
        return {
            "seo_metadata": {
                "title": "Stateful Multi-Agent Workflows with LangGraph",
                "meta_description": "Learn how LangGraph enables cyclic multi-agent workflows and HITL.",
                "tags": ["langgraph", "ai-agents", "python"],
                "slug": "stateful-multi-agent-langgraph",
            }
        }

    with (
        patch("src.graph.researcher_node", side_effect=mock_researcher),
        patch("src.graph.outliner_node", side_effect=mock_outliner),
        patch("src.graph.writer_node", side_effect=mock_writer),
        patch("src.graph.fact_checker_node", side_effect=mock_fact_checker),
        patch("src.graph.editor_node", side_effect=mock_editor),
        patch("src.graph.seo_node", side_effect=mock_seo),
        patch("src.agents.publisher.OUTPUT_DIR", tmp_path),
    ):
        graph = build_graph(checkpointer=MemorySaver())
        config = {"configurable": {"thread_id": "test-thread-1"}}

        initial_state: ContentState = {
            "topic": "LangGraph Multi-Agent Workflows",
            "target_audience": "software engineers",
            "target_length": "1000-1200 words",
            "revision_count": 0,
            "human_approved": False,
            "human_feedback": "",
        }

        # Run until HITL interrupt
        result = graph.invoke(initial_state, config=config)
        assert "__interrupt__" in result
        assert call_counts["writer"] == 2  # 1 initial + 1 revision
        assert call_counts["fact_checker"] == 2
        assert call_counts["editor"] == 1

        # Send feedback -> routes back to Editor -> SEO -> HITL interrupt again
        result2 = graph.invoke(
            Command(resume={"action": "feedback", "feedback": "Make intro punchier"}),
            config=config,
        )
        assert "__interrupt__" in result2
        assert call_counts["editor"] == 2

        # Approve -> Publish
        final = graph.invoke(Command(resume={"action": "approve"}), config=config)
        assert final["human_approved"] is True
        assert "Applied feedback: Make intro punchier" in final["final_post"]

        output_file = tmp_path / "stateful-multi-agent-langgraph.md"
        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert 'slug: "stateful-multi-agent-langgraph"' in content
        assert "## References" in content
