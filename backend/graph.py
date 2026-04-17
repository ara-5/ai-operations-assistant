"""
LangGraph Agent Graph
=====================
Defines the multi-agent workflow:

    START → manager → research → analysis → report → END

The compiled graph is imported by main.py for both sync (invoke)
and async (astream) execution.
"""
from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from backend.agents.manager import run_manager
from backend.agents.research import run_research
from backend.agents.analysis import run_analysis
from backend.agents.report import run_report


# ── State ──────────────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    """The shared state object that flows through every node in the graph."""
    question: str
    context: Optional[str]
    routing_plan: Dict[str, Any]
    research_findings: str
    analysis_results: Dict[str, Any]
    final_report: str
    current_step: str
    errors: List[str]


# ── Graph Builder ──────────────────────────────────────────────────────────────

def build_graph() -> StateGraph:
    """
    Construct and compile the LangGraph StateGraph.

    Node sequence:
        manager   → Understands question, creates routing plan
        research  → Gathers relevant information
        analysis  → Extracts insights and structures findings
        report    → Formats final stakeholder report
    """
    workflow = StateGraph(AgentState)

    # Register agent nodes
    workflow.add_node("manager", run_manager)
    workflow.add_node("research", run_research)
    workflow.add_node("analysis", run_analysis)
    workflow.add_node("report", run_report)

    # Sequential edges
    workflow.add_edge(START, "manager")
    workflow.add_edge("manager", "research")
    workflow.add_edge("research", "analysis")
    workflow.add_edge("analysis", "report")
    workflow.add_edge("report", END)

    return workflow.compile()


# ── Compiled Graph (singleton) ─────────────────────────────────────────────────

agent_graph = build_graph()


# ── Helpers ───────────────────────────────────────────────────────────────────

def get_initial_state(question: str, context: Optional[str] = None) -> AgentState:
    """Return a clean initial state for a new agent pipeline run."""
    return AgentState(
        question=question,
        context=context or "",
        routing_plan={},
        research_findings="",
        analysis_results={},
        final_report="",
        current_step="starting",
        errors=[],
    )
