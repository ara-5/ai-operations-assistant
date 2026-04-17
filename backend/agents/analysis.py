"""
Analysis Sub-Agent
==================
Interprets research findings and produces a structured JSON object
containing key insights, trends, risks, opportunities, and recommendations.
"""
import json
import re

import anthropic

from backend.config import ANTHROPIC_API_KEY, CLAUDE_MODEL, MAX_TOKENS

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """You are the Analysis Agent in an AI Operations Assistant.

Your job is to interpret raw research findings and produce structured business intelligence.

Respond ONLY with a valid JSON object — no markdown fences, no extra text:

{
  "executive_summary": "2-3 sentence summary of the most critical finding",
  "key_insights": [
    {"insight": "...", "impact": "high|medium|low", "evidence": "..."}
  ],
  "trends": [
    {"trend": "...", "direction": "positive|negative|neutral", "magnitude": "..."}
  ],
  "risks": [
    {"risk": "...", "likelihood": "high|medium|low", "mitigation": "..."}
  ],
  "opportunities": [
    {"opportunity": "...", "potential_impact": "...", "action_required": "..."}
  ],
  "kpis": {
    "metric_name": "value or qualitative assessment"
  },
  "recommendations": [
    {
      "priority": 1,
      "action": "...",
      "rationale": "...",
      "timeline": "immediate|30-days|90-days|long-term"
    }
  ],
  "confidence_level": "high|medium|low",
  "data_quality": "Assessment of the underlying research quality"
}"""


def _extract_json(text: str) -> dict:
    """Robustly extract JSON from Claude's analysis response."""
    text = re.sub(r"```(?:json)?\s*", "", text)
    text = re.sub(r"```", "", text).strip()

    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end])
        except json.JSONDecodeError:
            pass

    # Fallback structure
    return {
        "executive_summary": text[:500] if text else "Analysis could not be structured.",
        "key_insights": [],
        "trends": [],
        "risks": [],
        "opportunities": [],
        "kpis": {},
        "recommendations": [],
        "confidence_level": "low",
        "data_quality": "Could not parse structured analysis.",
    }


def run_analysis(state: dict) -> dict:
    """
    Analysis node — interprets research findings and extracts structured insights.

    Args:
        state: Graph state with 'question', 'research_findings', 'routing_plan'.

    Returns:
        Updated state keys: analysis_results, current_step.
    """
    question = state["question"]
    research_findings = state.get("research_findings", "No research findings provided.")
    routing_plan = state.get("routing_plan", {})
    analysis_focus = routing_plan.get("analysis_focus", "General insights and trends")
    key_metrics = routing_plan.get("key_metrics", [])

    user_message = (
        f"Original Question: {question}\n\n"
        f"Analysis Focus: {analysis_focus}\n\n"
        f"Key Metrics to Analyse: {', '.join(key_metrics) if key_metrics else 'General metrics'}\n\n"
        f"Research Findings:\n{research_findings}\n\n"
        "Please provide a comprehensive structured analysis."
    )

    try:
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=MAX_TOKENS["analysis"],
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )
        analysis_results = _extract_json(response.content[0].text)

    except Exception as exc:
        analysis_results = {
            "executive_summary": f"Analysis error: {exc}",
            "key_insights": [],
            "trends": [],
            "risks": [],
            "opportunities": [],
            "kpis": {},
            "recommendations": [],
            "confidence_level": "low",
            "data_quality": "Error during analysis.",
        }
        return {
            **state,
            "analysis_results": analysis_results,
            "current_step": "report",
            "errors": state.get("errors", []) + [f"Analysis error: {exc}"],
        }

    return {
        **state,
        "analysis_results": analysis_results,
        "current_step": "report",
    }
