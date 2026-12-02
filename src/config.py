"""Configuration, LLM factory, and observability helpers for Content Studio."""

import os
from typing import Any
from dotenv import load_dotenv
from langchain_core.language_models.chat_models import BaseChatModel

load_dotenv()


def get_llm(temperature: float | None = None) -> BaseChatModel:
    """Return a configured LangChain chat model based on environment variables."""
    provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    model = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()
    temp = (
        temperature
        if temperature is not None
        else float(os.getenv("LLM_TEMPERATURE", "0.3"))
    )

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=model, temperature=temp)

    if provider in ("google", "gemini"):
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=model, temperature=temp)

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(model=model, temperature=temp)

    raise ValueError(
        f"Unsupported LLM_PROVIDER '{provider}'. "
        "Choose one of: openai, google, anthropic."
    )


def get_callbacks() -> list[Any]:
    """Return optional observability callbacks (e.g., Langfuse)."""
    callbacks: list[Any] = []
    use_langfuse = os.getenv("USE_LANGFUSE", "false").strip().lower() == "true"

    if use_langfuse:
        public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
        secret_key = os.getenv("LANGFUSE_SECRET_KEY", "").strip()
        if public_key and secret_key:
            try:
                from langfuse.langchain import CallbackHandler

                callbacks.append(CallbackHandler(public_key=public_key))
            except ImportError:
                from langfuse.callback import CallbackHandler

                callbacks.append(
                    CallbackHandler(
                        public_key=public_key,
                        secret_key=secret_key,
                        host=os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
                    )
                )
    return callbacks


def format_research_corpus(research_corpus: list[dict[str, str]]) -> str:
    """Format structured research sources into a numbered prompt context block."""
    if not research_corpus:
        return "No research sources available."

    blocks: list[str] = []
    for idx, src in enumerate(research_corpus, start=1):
        title = src.get("title", "Untitled Source")
        url = src.get("url", "")
        content = src.get("content", "").strip()
        blocks.append(f"[{idx}] {title}\nURL: {url}\nContent: {content}")
    return "\n\n---\n\n".join(blocks)

def extract_text(content: Any) -> str:
    """Extract plain Markdown text from string or structured content blocks."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts).strip()
    return str(content).strip()