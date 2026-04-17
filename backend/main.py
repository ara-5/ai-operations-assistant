"""
FastAPI Application — AI Operations Assistant
=============================================
Endpoints:
  GET  /health              → Health check
  POST /api/query           → Run full pipeline (blocking, returns JSON)
  POST /api/query/stream    → Run pipeline with SSE streaming
"""
import json
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from backend.config import CLAUDE_MODEL
from backend.schemas import HealthResponse, QueryResponse, QuestionRequest
from backend.graph import agent_graph, get_initial_state

# ── App Setup ──────────────────────────────────────────────────────────────────

app = FastAPI(
    title="AI Operations Assistant",
    description=(
        "A multi-agent AI system powered by Claude Sonnet. "
        "Routes business questions through: "
        "Manager → Research → Analysis → Report."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Agent Metadata ─────────────────────────────────────────────────────────────

AGENT_LABELS: dict[str, str] = {
    "manager":  "🧠 Manager Agent",
    "research": "🔍 Research Agent",
    "analysis": "📊 Analysis Agent",
    "report":   "📝 Report Agent",
}

AGENT_SEQUENCE = ["manager", "research", "analysis", "report"]

# ── Streaming Helper ───────────────────────────────────────────────────────────

async def stream_agent_events(
    question: str, context: str = ""
) -> AsyncGenerator[dict, None]:
    """
    Runs the LangGraph pipeline and yields SSE events for each agent.

    Event shapes
    ────────────
    pipeline_start   : { type, question, agents, message }
    agent_start      : { type, agent, label, message }
    agent_complete   : { type, agent, label, summary, errors }
    pipeline_complete: { type, final_report, routing_plan, errors }
    error            : { type, message }
    """
    initial_state = get_initial_state(question, context)

    # ── Announce pipeline start ──
    yield {
        "event": "pipeline_start",
        "data": json.dumps({
            "type": "pipeline_start",
            "question": question,
            "agents": AGENT_SEQUENCE,
            "message": "Pipeline starting — routing your question through agents…",
        }),
    }

    # Pre-announce the first agent before the graph starts running
    yield {
        "event": "agent_start",
        "data": json.dumps({
            "type": "agent_start",
            "agent": "manager",
            "label": AGENT_LABELS["manager"],
            "message": f"{AGENT_LABELS['manager']} is analysing your question…",
        }),
    }

    announced: set[str] = {"manager"}

    try:
        async for update in agent_graph.astream(initial_state):
            for node_name, node_output in update.items():

                # Pre-announce the NEXT agent while current one just finished
                current_idx = (
                    AGENT_SEQUENCE.index(node_name)
                    if node_name in AGENT_SEQUENCE
                    else -1
                )
                next_idx = current_idx + 1
                if next_idx < len(AGENT_SEQUENCE):
                    next_agent = AGENT_SEQUENCE[next_idx]
                    if next_agent not in announced:
                        announced.add(next_agent)
                        yield {
                            "event": "agent_start",
                            "data": json.dumps({
                                "type": "agent_start",
                                "agent": next_agent,
                                "label": AGENT_LABELS.get(next_agent, next_agent),
                                "message": (
                                    f"{AGENT_LABELS.get(next_agent, next_agent)} "
                                    "is processing…"
                                ),
                            }),
                        }

                # Emit completion event for the finished node
                yield {
                    "event": "agent_complete",
                    "data": json.dumps({
                        "type": "agent_complete",
                        "agent": node_name,
                        "label": AGENT_LABELS.get(node_name, node_name),
                        "summary": _summarise_output(node_name, node_output),
                        "errors": node_output.get("errors", []),
                    }),
                }

                # Final event after report node
                if node_name == "report":
                    yield {
                        "event": "pipeline_complete",
                        "data": json.dumps({
                            "type": "pipeline_complete",
                            "final_report": node_output.get("final_report", ""),
                            "routing_plan": node_output.get("routing_plan", {}),
                            "errors": node_output.get("errors", []),
                        }),
                    }

    except Exception as exc:
        yield {
            "event": "error",
            "data": json.dumps({"type": "error", "message": str(exc)}),
        }


def _summarise_output(node_name: str, output: dict) -> str:
    """Return a short human-readable summary of a node's output."""
    if node_name == "manager":
        return output.get("routing_plan", {}).get(
            "understanding", "Routing plan created."
        )
    if node_name == "research":
        text = output.get("research_findings", "")
        return (text[:220] + "…") if len(text) > 220 else text
    if node_name == "analysis":
        return output.get("analysis_results", {}).get(
            "executive_summary", "Analysis complete."
        )
    if node_name == "report":
        lines = [
            ln for ln in output.get("final_report", "").split("\n") if ln.strip()
        ]
        return " ".join(lines[:2])[:280]
    return f"{node_name} completed."


# ── Routes ─────────────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
async def root() -> dict:
    return {
        "name": "AI Operations Assistant",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
        "endpoints": ["/api/query", "/api/query/stream"],
    }


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health() -> HealthResponse:
    """Health check — confirms the API is running and returns the active model."""
    return HealthResponse(status="ok", model=CLAUDE_MODEL, version="1.0.0")


@app.post("/api/query", response_model=QueryResponse, tags=["Agents"])
async def query(request: QuestionRequest) -> QueryResponse:
    """
    **Blocking endpoint** — runs the full agent pipeline and returns the
    complete result in a single JSON response when all agents finish.

    Use `/api/query/stream` for real-time progress updates.
    """
    initial_state = get_initial_state(request.question, request.context or "")
    try:
        result = agent_graph.invoke(initial_state)
        return QueryResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/query/stream", tags=["Agents"])
async def query_stream(request: QuestionRequest) -> EventSourceResponse:
    """
    **Streaming endpoint** — returns a Server-Sent Events (SSE) stream.

    Event types (listen with `addEventListener`):
    - `pipeline_start`   — Pipeline has started
    - `agent_start`      — An agent is about to begin work
    - `agent_complete`   — An agent finished (includes output summary)
    - `pipeline_complete`— All agents done; includes the full `final_report`
    - `error`            — Something went wrong

    **JavaScript example:**
    ```js
    const res = await fetch('/api/query/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: 'What are our Q3 risks?' }),
    });
    const reader = res.body.getReader();
    // or use EventSource with a compatible SSE client library
    ```
    """
    async def generate():
        async for event in stream_agent_events(
            question=request.question,
            context=request.context or "",
        ):
            yield event

    return EventSourceResponse(generate())
