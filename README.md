# Content Studio

![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-1C3C3C?logo=langchain&logoColor=white)
![Observability](https://img.shields.io/badge/Tracing-LangSmith-2E7D32)
![Tests](https://img.shields.io/badge/Tests-4%20Passed-success)

**Content Studio** is a production-ready, multi-agent editorial pipeline built with **Python** and **LangGraph**. From a single topic prompt, 6 specialized agents collaborate over a strongly typed shared state to research, outline, draft, fact-check (with a bounded revision loop), edit, optimize for SEO, and pause at a Human-in-the-loop (HITL) approval gate before publishing a citation-backed Markdown blog post.

---

## Why LangGraph over n8n?

| Criterion | LangGraph (Chosen) | n8n |
|---|---|---|
| **Cyclic Revision Loops** | Native stateful cycles (`Fact-checker -> Writer -> Fact-checker`) bounded by `revision_count < 2`. | Primarily DAG-oriented; cyclic agent feedback requires fragile webhook/loop workarounds. |
| **Type Safety & Schemas** | Strongly typed `ContentState` (`TypedDict`) + Pydantic `with_structured_output` (`FactCheckResult`, `SEOMetadata`). | Untyped JSON payloads between nodes. |
| **Version Control & Testing** | Pure Python modules, Git-diffable prompts, and deterministic `pytest` unit/integration tests. | Large exported workflow JSON blobs that are hard to code-review and unit-test. |
| **Observability** | Zero-boilerplate native **LangSmith** tracing (`LANGCHAIN_TRACING_V2=true`) + optional **Langfuse** callback handler. | Requires custom HTTP/logging nodes per step. |
| **Human-in-the-loop** | First-class `interrupt()` + `MemorySaver` checkpointer supporting `approve`, `feedback`, and `reject`. | Requires external wait/webhook triggers. |

---

## Architecture

```mermaid
flowchart TD
    START([Start: Topic Prompt]) --> R[1. Researcher<br/>Tavily / DuckDuckGo]
    R --> O[2. Outliner<br/>Source-mapped Outline]
    O --> W[3. Writer<br/>Draft / Revise with Citations]
    W --> FC[4. Fact-checker<br/>Structured Verification]

    FC -->|is_fact_checked == False<br/>AND revision_count < 2| W
    FC -->|is_fact_checked == True<br/>OR revision_count >= 2| E[5. Editor<br/>Style, Audience & Length]

    E --> SEO[6. SEO Agent<br/>Title, Description, Tags, Slug]
    SEO --> HITL{Human-in-the-loop Gate<br/>interrupt}

    HITL -->|feedback| E
    HITL -->|approve| PUB[Publish Node<br/>output/slug.md]
    HITL -->|reject| END_NODE([End: Not Published])
    PUB --> END_NODE
```

### Shared State (`ContentState`)

All nodes read and update a shared `TypedDict` defined in [`src/state.py`](src/state.py):
- `topic`, `target_audience`, `target_length`
- `research_corpus`: `list[SourceItem]` (`title`, `url`, `content`)
- `outline`: structured Markdown outline mapped to sources
- `draft`: current article draft with inline citations
- `review_notes`, `is_fact_checked`, `revision_count` (max 2 revisions)
- `edited_post`: polished Markdown body
- `seo_metadata`: `title`, `meta_description`, `tags`, `slug`
- `human_approved`, `human_feedback`
- `final_post`: complete YAML frontmatter + body + `## References`

---

## Model & Provider Choices per Agent Role

The LLM factory in [`src/config.py`](src/config.py) supports **OpenAI**, **Google Gemini**, and **Anthropic** via `.env` (`LLM_PROVIDER`, `LLM_MODEL`), while each agent role is configured with an appropriate temperature and output schema:

| Agent Role | Provider / Model Strategy | Temperature | Output Mode | Rationale |
|---|---|---|---|---|
| **1. Researcher** | Tavily Search API (`duckduckgo-search` fallback) | N/A (search tool) | `list[SourceItem]` | Grounds the pipeline in 5–8 real web sources without LLM hallucination; automatic DuckDuckGo fallback works with zero API keys. |
| **2. Outliner** | Configurable LLM (`gemini-3.5-flash-lite` / `gpt-4o-mini`) | `0.3` | Markdown text | Balances coherent section structure with strict mapping of key claims to `[Source Title](URL)`. |
| **3. Writer** | Configurable LLM (`gemini-3.5-flash-lite` / `gpt-4o-mini`) | `0.3` | Markdown text | Writes fluent prose grounded in `research_corpus` and applies `review_notes` during revision cycles. |
| **4. Fact-checker** | Configurable LLM | `0.0` (deterministic) | `with_structured_output(FactCheckResult)` | Zero temperature + Pydantic schema guarantees reliable boolean `is_fact_checked` routing and specific `review_notes`. |
| **5. Editor** | Configurable LLM | `0.3` | Markdown text | Refines tone, flow, `target_audience` fit, and `target_length` while preserving all inline citations and incorporating `human_feedback`. |
| **6. SEO Agent** | Configurable LLM | `0.2` (low variance) | `with_structured_output(SEOMetadata)` | Low temperature + Pydantic schema ensures clean `title`, `meta_description`, `tags`, and sanitized kebab-case `slug`. |

---

## Project Structure

```text
content-studio/
├── main.py                     # Rich CLI entry point + HITL interactive gate
├── requirements.txt            # Python dependencies
├── pyproject.toml              # Pytest configuration
├── .env.example                # Environment variable template
├── output/                     # Published Markdown artifacts (<slug>.md)
├── src/
│   ├── config.py               # .env loader, LLM factory, Langfuse callbacks, extract_text
│   ├── state.py                # ContentState & Pydantic structured output schemas
│   ├── graph.py                # LangGraph StateGraph, conditional loop, MemorySaver + interrupt()
│   └── agents/
│       ├── prompts.py          # System prompts for all agents
│       ├── researcher.py       # 1. Researcher (Tavily + DuckDuckGo fallback)
│       ├── outliner.py         # 2. Outliner
│       ├── writer.py           # 3. Writer (draft & revision loop)
│       ├── fact_checker.py     # 4. Fact-checker
│       ├── editor.py           # 5. Editor
│       ├── seo_agent.py        # 6. SEO Agent
│       └── publisher.py        # YAML frontmatter + References writer
└── tests/
    └── test_graph_loop.py      # Unit & integration tests (Fact-checker loop + HITL)
```

---

## Setup & Usage

### 1. Install Dependencies

```bash
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure `.env`

```bash
cp .env.example .env
```

Set your LLM provider (`openai`, `google`, or `anthropic`), API key, and observability settings:
- **LangSmith (default):** `LANGCHAIN_TRACING_V2=true`, `LANGCHAIN_API_KEY=...`, `LANGCHAIN_PROJECT=content-studio` (set `LANGCHAIN_ENDPOINT=https://eu.api.smith.langchain.com` for EU workspaces).
- **Langfuse (optional):** `USE_LANGFUSE=true`, `LANGFUSE_PUBLIC_KEY=...`, `LANGFUSE_SECRET_KEY=...`.
- **Web Search:** Set `TAVILY_API_KEY` for Tavily, or leave unset to use the automatic DuckDuckGo fallback.

### 3. Run the Pipeline

```bash
python main.py --topic "How Multi-Agent AI Systems Work in Production" --audience "software engineers" --length "800-1000 words"
```

At the **Human-in-the-loop Gate**, you can:
- `approve` — publish to `output/<slug>.md`
- `feedback` — send editorial instructions back to the **Editor** and re-preview
- `reject` — abort without publishing

### 4. Run Tests

```bash
pytest -v
```

---

## Example Output & Observability Trace

- **Example Produced Post:** [`output/multi-agent-ai-systems-production.md`](output/multi-agent-ai-systems-production.md)
  - Generated from `"How Multi-Agent AI Systems Work in Production"` with 8 grounded sources, inline citations `[1]`–`[8]`, YAML frontmatter, and a `## References` section.
- **Full Pipeline LangSmith Trace (Public):** [View Live Trace in LangSmith (EU)](https://eu.smith.langchain.com/public/4fbf2ecf-7605-4145-9f75-4fded4fa2812/r)
  - Captures the full execution including the **Fact-checker → Writer** revision loop (`Revision #1` & `Revision #2`), **Editor**, **SEO Agent**, **HITL `interrupt()`**, and **Publisher**.

---

## Retrospective: What Worked & What Didn't

### What Worked Well
- **Typed State + Structured Outputs:** Combining `ContentState` (`TypedDict`) with Pydantic `with_structured_output` for `FactCheckResult` and `SEOMetadata` made conditional routing (`route_after_fact_check`) and YAML frontmatter generation deterministic and bug-free.
- **Bounded Revision Loop:** Capping the `Fact-checker -> Writer` cycle at `revision_count < 2` prevented infinite loops while ensuring unsupported claims were flagged and rewritten.
- **First-Class HITL with `interrupt()`:** LangGraph's `MemorySaver` + `Command(resume=...)` made pausing before publication and looping back to the Editor on human feedback clean and natural.
- **Zero-Key Search Fallback:** Falling back from Tavily to DuckDuckGo allowed end-to-end runs without requiring a paid search key.
- **Provider Flexibility:** Testing on `gemini-3.5-flash-lite` uncovered that `langchain-google-genai` can return structured content blocks (`list[dict]`) instead of plain `str`; adding `extract_text()` in `src/config.py` made all agents resilient across providers.

### What Didn't / Limitations & Trade-offs
- **DuckDuckGo Rate Limiting:** Rapid consecutive runs without a `TAVILY_API_KEY` can trigger DuckDuckGo rate limits (returning 0 sources); adding a Tavily key or local RAG corpus makes retrieval consistently reliable.
- **Snippet-Level Verification:** Search APIs return short snippets rather than full article text, limiting how deeply the Fact-checker can verify nuanced claims.
- **In-Memory Checkpointer:** `MemorySaver` works great for a single CLI session, whereas a multi-user web deployment would require a persistent checkpointer (`SqliteSaver` or `PostgresSaver`).