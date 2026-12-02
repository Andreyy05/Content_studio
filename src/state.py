"""Shared state and structured output schemas for Content Studio."""

from typing import TypedDict
from pydantic import BaseModel, Field


class SourceItem(TypedDict):
    """A single structured research source collected by the Researcher."""

    title: str
    url: str
    content: str


class SEOMetadataDict(TypedDict):
    """Structured SEO metadata dictionary stored in ContentState."""

    title: str
    meta_description: str
    tags: list[str]
    slug: str


class FactCheckResult(BaseModel):
    """Structured output schema for the Fact-checker agent."""

    is_fact_checked: bool = Field(
        description=(
            "True if all factual claims in the draft are supported by the "
            "research corpus and properly cited; False if any claims are "
            "unsupported, exaggerated, or misattributed."
        )
    )
    review_notes: str = Field(
        description=(
            "Detailed, actionable feedback listing every unsupported or "
            "exaggerated claim and what needs to be fixed, or a brief "
            "confirmation if all claims are verified."
        )
    )


class SEOMetadata(BaseModel):
    """Structured output schema for the SEO agent."""

    title: str = Field(
        description="Compelling, SEO-optimized blog post title (50-65 chars)."
    )
    meta_description: str = Field(
        description="Concise meta description summarizing the post (140-160 chars)."
    )
    tags: list[str] = Field(
        description="4-7 relevant keywords/tags in lowercase."
    )
    slug: str = Field(
        description="URL-friendly lowercase kebab-case slug (e.g. 'ai-agent-workflows')."
    )


class ContentState(TypedDict, total=False):
    """Shared state passed between all nodes in the Content Studio LangGraph."""

    topic: str
    target_audience: str
    target_length: str
    research_corpus: list[SourceItem]
    outline: str
    draft: str
    review_notes: str
    revision_count: int
    is_fact_checked: bool
    edited_post: str
    seo_metadata: SEOMetadataDict
    human_approved: bool
    human_feedback: str
    final_post: str
