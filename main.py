"""CLI entry point for Content Studio."""

import argparse
import uuid
from typing import Any
from dotenv import load_dotenv
from langgraph.types import Command
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from src.config import get_callbacks
from src.graph import build_graph

load_dotenv()
console = Console()

NODE_LABELS = {
    "researcher": "1. Researcher — Gathering web sources",
    "outliner": "2. Outliner — Structuring outline & claims",
    "writer": "3. Writer — Drafting / revising article",
    "fact_checker": "4. Fact-checker — Verifying claims & citations",
    "editor": "5. Editor — Polishing style, audience & length",
    "seo_agent": "6. SEO Agent — Generating metadata & slug",
    "publish": "7. Publisher — Writing Markdown artifact",
}


def _display_node_update(node_name: str, update: dict[str, Any]) -> None:
    label = NODE_LABELS.get(node_name, node_name)
    console.print(f"[bold cyan]✓ {label}[/bold cyan]")

    if node_name == "researcher":
        count = len(update.get("research_corpus", []))
        console.print(f"  [dim]Collected {count} sources.[/dim]")
    elif node_name == "writer":
        rev = update.get("revision_count", 0)
        if rev > 0:
            console.print(f"  [yellow]Revision #{rev} completed.[/yellow]")
    elif node_name == "fact_checker":
        passed = update.get("is_fact_checked", False)
        status = "[green]PASSED[/green]" if passed else "[red]NEEDS REVISION[/red]"
        console.print(f"  Fact-check status: {status}")


def _display_hitl_preview(payload: dict[str, Any]) -> None:
    seo = payload.get("seo_metadata", {})
    preview = payload.get("preview", "")

    table = Table(title="SEO Metadata", show_header=False, border_style="magenta")
    table.add_column("Field", style="bold")
    table.add_column("Value")
    table.add_row("Title", seo.get("title", ""))
    table.add_row("Description", seo.get("meta_description", ""))
    table.add_row("Slug", seo.get("slug", ""))
    table.add_row("Tags", ", ".join(seo.get("tags", [])))

    console.print()
    console.print(table)
    console.print(
        Panel(
            Markdown(preview[:2000] + ("\n\n..." if len(preview) > 2000 else "")),
            title="Article Preview",
            border_style="blue",
        )
    )


def run_pipeline(topic: str, target_audience: str, target_length: str) -> None:
    """Run the Content Studio LangGraph pipeline with interactive HITL approval."""
    graph = build_graph()
    thread_id = str(uuid.uuid4())
    callbacks = get_callbacks()

    config: dict[str, Any] = {"configurable": {"thread_id": thread_id}}
    if callbacks:
        config["callbacks"] = callbacks

    current_input: Any = {
        "topic": topic,
        "target_audience": target_audience,
        "target_length": target_length,
        "revision_count": 0,
        "human_approved": False,
        "human_feedback": "",
    }

    console.print(
        Panel.fit(
            f"[bold]Topic:[/bold] {topic}\n"
            f"[bold]Audience:[/bold] {target_audience}\n"
            f"[bold]Length:[/bold] {target_length}",
            title="Content Studio",
            border_style="green",
        )
    )

    while True:
        interrupted_payload: dict[str, Any] | None = None

        for event in graph.stream(current_input, config=config, stream_mode="updates"):
            if "__interrupt__" in event:
                interrupts = event["__interrupt__"]
                if interrupts:
                    interrupted_payload = interrupts[0].value
                continue

            for node_name, update in event.items():
                if isinstance(update, dict):
                    _display_node_update(node_name, update)

        if interrupted_payload is not None:
            _display_hitl_preview(interrupted_payload)
            action = Prompt.ask(
                "\nHuman-in-the-loop Gate — Choose action",
                choices=["approve", "feedback", "reject"],
                default="approve",
            )
            if action == "feedback":
                fb = Prompt.ask("Enter editorial feedback for the Editor")
                current_input = Command(resume={"action": "feedback", "feedback": fb})
            else:
                current_input = Command(resume={"action": action})
            continue

        break

    final_state = graph.get_state(config).values
    if final_state.get("human_approved") and final_state.get("final_post"):
        slug = final_state.get("seo_metadata", {}).get("slug", "blog-post")
        console.print(
            f"\n[bold green]Published successfully![/bold green] Saved to [underline]output/{slug}.md[/underline]"
        )
    else:
        console.print("\n[bold yellow]Pipeline finished without publishing (rejected).[/bold yellow]")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Content Studio — Multi-Agent Blog Generator")
    parser.add_argument("--topic", type=str, help="Blog post topic")
    parser.add_argument(
        "--audience",
        type=str,
        default="tech-savvy professionals",
        help="Target audience",
    )
    parser.add_argument(
        "--length",
        type=str,
        default="1000-1200 words",
        help="Target article length",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    topic_input = args.topic or Prompt.ask("[bold]Enter blog post topic[/bold]")
    run_pipeline(
        topic=topic_input.strip(),
        target_audience=args.audience.strip(),
        target_length=args.length.strip(),
    )
