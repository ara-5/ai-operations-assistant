"""
Research Sub-Agent
==================
Gathers relevant information from local documents (txt / pdf) and
Claude's trained knowledge based on the Manager Agent's routing plan.
"""
import os

import anthropic

from backend.config import ANTHROPIC_API_KEY, CLAUDE_MODEL, SAMPLE_DOCS_PATH, MAX_TOKENS

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """You are the Research Agent in an AI Operations Assistant.

Your job is to gather comprehensive, accurate information relevant to the business question.

Guidelines:
- Be thorough and specific — vague generalities are not useful.
- Include concrete data points, numbers, percentages, and dates where available.
- Organise findings with clear section headings.
- Explicitly flag any information gaps or areas of uncertainty.
- Base findings on the provided documents first; supplement with general business knowledge.

Structure your response exactly as:

## Key Findings
[Most important facts that directly answer the research focus]

## Supporting Data & Evidence
[Specific numbers, dates, sources, quotes from documents]

## Relevant Trends
[Patterns, trajectories, and market context]

## Information Gaps
[What is missing or uncertain — be honest]
"""


def _load_documents() -> str:
    """Load text content from all readable files in the sample docs directory."""
    if not os.path.exists(SAMPLE_DOCS_PATH):
        return ""

    chunks: list[str] = []
    for filename in sorted(os.listdir(SAMPLE_DOCS_PATH)):
        filepath = os.path.join(SAMPLE_DOCS_PATH, filename)
        if not os.path.isfile(filepath):
            continue
        try:
            if filename.lower().endswith((".txt", ".md", ".csv")):
                with open(filepath, "r", encoding="utf-8", errors="ignore") as fh:
                    chunks.append(f"=== Document: {filename} ===\n{fh.read()}\n")

            elif filename.lower().endswith(".pdf"):
                try:
                    from pypdf import PdfReader

                    reader = PdfReader(filepath)
                    text = "\n".join(p.extract_text() or "" for p in reader.pages)
                    chunks.append(f"=== Document: {filename} ===\n{text}\n")
                except ImportError:
                    pass  # pypdf not installed — skip silently

        except Exception:
            pass  # Unreadable file — skip silently

    return "\n".join(chunks)


def run_research(state: dict) -> dict:
    """
    Research node — gathers information relevant to the routing plan's research focus.

    Args:
        state: Graph state with 'question', 'routing_plan'.

    Returns:
        Updated state keys: research_findings, current_step.
    """
    question = state["question"]
    routing_plan = state.get("routing_plan", {})
    research_focus = routing_plan.get("research_focus", question)
    business_context = routing_plan.get("business_context", "")
    key_metrics = routing_plan.get("key_metrics", [])

    documents = _load_documents()

    # Build the prompt
    parts = [
        f"Business Question: {question}",
        f"Research Focus: {research_focus}",
    ]
    if business_context:
        parts.append(f"Business Context: {business_context}")
    if key_metrics:
        parts.append(f"Key Metrics to Find: {', '.join(key_metrics)}")
    if documents:
        parts.append(f"\n--- Provided Documents ---\n{documents}")
    else:
        parts.append(
            "\n(No local documents found — use your trained knowledge to research this topic.)"
        )

    user_message = "\n\n".join(parts)

    try:
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=MAX_TOKENS["research"],
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )
        research_findings = response.content[0].text

    except Exception as exc:
        research_findings = f"⚠️ Research encountered an error: {exc}"
        return {
            **state,
            "research_findings": research_findings,
            "current_step": "analysis",
            "errors": state.get("errors", []) + [f"Research error: {exc}"],
        }

    return {
        **state,
        "research_findings": research_findings,
        "current_step": "analysis",
    }
