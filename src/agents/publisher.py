"""Publisher node: formats YAML frontmatter + body + References and saves to output/<slug>.md."""

from pathlib import Path
from typing import Any
from src.state import ContentState

OUTPUT_DIR = Path("output")


def _yaml_escape(value: str) -> str:
    escaped = value.replace('"', '\\"')
    return f'"{escaped}"'


def _build_references_section(research_corpus: list[dict[str, str]]) -> str:
    if not research_corpus:
        return ""
    lines = ["## References", ""]
    for idx, src in enumerate(research_corpus, start=1):
        title = src.get("title", "Untitled Source")
        url = src.get("url", "")
        lines.append(f"{idx}. [{title}]({url})")
    return "\n".join(lines)


def publish_node(state: ContentState) -> dict[str, Any]:
    """Assemble final Markdown with YAML frontmatter and save to output/<slug>.md."""
    seo = state.get("seo_metadata", {})
    title = seo.get("title", state["topic"])
    description = seo.get("meta_description", "")
    slug = seo.get("slug", "blog-post")
    tags = seo.get("tags", [])

    tags_yaml = "\n".join(f"  - {_yaml_escape(tag)}" for tag in tags)
    frontmatter = (
        "---\n"
        f"title: {_yaml_escape(title)}\n"
        f"description: {_yaml_escape(description)}\n"
        f"slug: {_yaml_escape(slug)}\n"
        "tags:\n"
        f"{tags_yaml}\n"
        "---"
    )

    body = state.get("edited_post", state.get("draft", "")).strip()
    references = _build_references_section(state.get("research_corpus", []))

    parts = [frontmatter, body]
    if references:
        parts.append(references)
    final_post = "\n\n".join(parts) + "\n"

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / f"{slug}.md"
    output_path.write_text(final_post, encoding="utf-8")

    return {"final_post": final_post}
