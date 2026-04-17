"""
Manager Agent — Orchestrator
============================
Receives the business question, understands it deeply, and produces a
structured routing plan that guides the downstream sub-agents.
"""
import json
import re

import anthropic

from backend.config import ANTHROPIC_API_KEY, CLAUDE_MODEL, MAX_TOKENS

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """You are the Manager Agent in an AI Operations Assistant system.

Your responsibilities:
1. Understand the business question clearly and precisely.
2. Identify what information needs to be researched.
3. Determine what kind of analysis will produce the most value.
4. Specify the ideal format for the final stakeholder report.

You coordinate three specialist sub-agents:
- Research Agent  : Gathers relevant data, facts, and information.
- Analysis Agent  : Interprets findings, extracts insights, identifies risks/opportunities.
- Report Agent    : Formats everything into a clean report for a non-technical executive.

Respond ONLY with a valid JSON object — no markdown fences, no extra text:

{
  "understanding": "Your precise interpretation of the question",
  "business_context": "Key assumptions or domain context to keep in mind",
  "research_focus": "Exactly what the Research Agent should gather",
  "analysis_focus": "Patterns, trends, risks, KPIs the Analysis Agent should surface",
  "report_style": "executive_summary",
  "key_metrics": ["metric_a", "metric_b"],
  "priority": "high",
  "routing": ["research", "analysis", "report"]
}"""


def _extract_json(text: str) -> dict:
    """Robustly extract a JSON object from Claude's response."""
    # Strip markdown code fences if present
    text = re.sub(r"```(?:json)?\s*", "", text)
    text = re.sub(r"```", "", text).strip()

    # Find outermost { ... }
    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end])
        except json.JSONDecodeError:
            pass

    # Fallback default plan
    return {
        "understanding": text[:400],
        "business_context": "Not specified",
        "research_focus": "General information related to the question",
        "analysis_focus": "Key insights, trends, and risks",
        "report_style": "executive_summary",
        "key_metrics": [],
        "priority": "medium",
        "routing": ["research", "analysis", "report"],
    }


def run_manager(state: dict) -> dict:
    """
    Manager node — analyses the business question and produces a routing plan.

    Args:
        state: Graph state with at minimum 'question' and optional 'context'.

    Returns:
        Updated state keys: routing_plan, current_step.
    """
    question = state["question"]
    context = state.get("context", "")

    user_message = f"Business Question: {question}"
    if context:
        user_message += f"\n\nAdditional Context: {context}"

    try:
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=MAX_TOKENS["manager"],
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )
        routing_plan = _extract_json(response.content[0].text)

    except Exception as exc:
        routing_plan = {
            "understanding": question,
            "business_context": "Error during planning",
            "research_focus": question,
            "analysis_focus": "General insights",
            "report_style": "executive_summary",
            "key_metrics": [],
            "priority": "medium",
            "routing": ["research", "analysis", "report"],
        }
        return {
            **state,
            "routing_plan": routing_plan,
            "current_step": "research",
            "errors": state.get("errors", []) + [f"Manager error: {exc}"],
        }

    return {
        **state,
        "routing_plan": routing_plan,
        "current_step": "research",
    }
