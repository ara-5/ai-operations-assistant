# 🤖 AI Operations Assistant

> **A production-ready multi-agent AI system powered by Claude Sonnet.**  
> Ask any business question — the system routes it through a pipeline of specialised AI agents and returns a professional stakeholder report.

[![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green?logo=fastapi)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2+-orange)](https://github.com/langchain-ai/langgraph)
[![Claude](https://img.shields.io/badge/Claude-Sonnet_4.5-purple?logo=anthropic)](https://console.anthropic.com)
[![Azure](https://img.shields.io/badge/Deploy-Azure_Container_Apps-0078D4?logo=microsoft-azure)](https://azure.microsoft.com)

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     User (HTTP Client)                       │
│               POST /api/query/stream  (SSE)                 │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI Backend                           │
│              Streaming via Server-Sent Events               │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                  LangGraph State Graph                       │
│    AgentState flows through nodes sequentially              │
└──────┬───────────┬───────────┬──────────────┬──────────────┘
       │           │           │              │
       ▼           ▼           ▼              ▼
  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
  │ Manager │→│Research │→│Analysis │→│ Report  │
  │  Agent  │ │  Agent  │ │  Agent  │ │  Agent  │
  │         │ │         │ │         │ │         │
  │ Routes  │ │Gathers  │ │Extracts │ │Formats  │
  │question │ │  facts  │ │insights │ │ report  │
  └─────────┘ └─────────┘ └─────────┘ └─────────┘
       │           │           │              │
       └───────────┴───────────┴──────────────┘
                           │
                           ▼
              ┌─────────────────────┐
              │  Stakeholder Report │
              │  (Markdown via SSE) │
              └─────────────────────┘
```

### Agent Responsibilities

| Agent | Role | Output |
|---|---|---|
| 🧠 **Manager** | Understands the question, creates a routing plan | JSON routing plan |
| 🔍 **Research** | Reads documents + applies Claude's knowledge | Markdown findings |
| 📊 **Analysis** | Extracts insights, trends, risks, recommendations | Structured JSON |
| 📝 **Report** | Formats everything for a non-technical stakeholder | Markdown report |

---

## ✨ Features

- **Multi-agent orchestration** via LangGraph `StateGraph`
- **Real-time streaming** using Server-Sent Events (SSE)
- **Document ingestion** — drop PDF or TXT files into `data/sample_docs/` for the Research Agent to read
- **Structured analysis** — JSON output with insights, trends, risks, KPIs, and prioritised recommendations
- **Two API modes** — blocking (`/api/query`) and streaming (`/api/query/stream`)
- **Azure-ready** — multi-stage Dockerfile with health check and non-root user
- **Interactive API docs** at `/docs` (Swagger UI)

---

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- An [Anthropic API key](https://console.anthropic.com/)

### 1. Clone & Install

```bash
git clone https://github.com/YOUR_USERNAME/ai-operations-assistant.git
cd ai-operations-assistant

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
```

Open `.env` and set your API key:

```env
ANTHROPIC_API_KEY=sk-ant-...your-key-here...
CLAUDE_MODEL=claude-sonnet-4-5
```

### 3. Run the Server

```bash
uvicorn backend.main:app --reload
```

Open [http://localhost:8000/docs](http://localhost:8000/docs) — you'll see the full interactive API documentation.

---

## 📡 API Reference

### `GET /health`

```json
{
  "status": "ok",
  "model": "claude-sonnet-4-5",
  "version": "1.0.0"
}
```

---

### `POST /api/query` — Blocking

Runs the full pipeline and returns a complete JSON response.

**Request:**
```json
{
  "question": "What are the main risks in our Q3 business performance?",
  "context": "We are a mid-size SaaS company."
}
```

**Response:**
```json
{
  "question": "...",
  "routing_plan": { "understanding": "...", "research_focus": "...", ... },
  "research_findings": "## Key Findings\n...",
  "analysis_results": {
    "executive_summary": "...",
    "key_insights": [...],
    "risks": [...],
    "recommendations": [...]
  },
  "final_report": "# Q3 Risk Assessment\n...",
  "current_step": "complete",
  "errors": []
}
```

---

### `POST /api/query/stream` — Streaming (SSE)

Returns a Server-Sent Events stream. Listen for these event types:

| Event | When | Data |
|---|---|---|
| `pipeline_start` | Pipeline begins | `{ question, agents, message }` |
| `agent_start` | Agent about to run | `{ agent, label, message }` |
| `agent_complete` | Agent finished | `{ agent, label, summary, errors }` |
| `pipeline_complete` | All done | `{ final_report, routing_plan, errors }` |
| `error` | Something failed | `{ message }` |

**JavaScript example:**

```javascript
const response = await fetch('http://localhost:8000/api/query/stream', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    question: 'What are the main risks in our Q3 business performance?'
  })
});

const reader = response.body.getReader();
const decoder = new TextDecoder();

while (true) {
  const { done, value } = await reader.read();
  if (done) break;

  const lines = decoder.decode(value).split('\n');
  for (const line of lines) {
    if (line.startsWith('data:')) {
      const data = JSON.parse(line.slice(5));
      if (data.type === 'pipeline_complete') {
        console.log('Final Report:', data.final_report);
      }
    }
  }
}
```

**cURL example:**

```bash
curl -X POST http://localhost:8000/api/query/stream \
  -H "Content-Type: application/json" \
  -d '{"question": "What are the key risks in Q3 performance?"}' \
  --no-buffer
```

---

## 📁 Project Structure

```
ai-operations-assistant/
│
├── backend/
│   ├── __init__.py
│   ├── main.py          # FastAPI app + SSE streaming
│   ├── graph.py         # LangGraph StateGraph definition
│   ├── config.py        # Configuration & validation
│   ├── schemas.py       # Pydantic request/response models
│   └── agents/
│       ├── __init__.py
│       ├── manager.py   # 🧠 Orchestrator agent
│       ├── research.py  # 🔍 Research sub-agent
│       ├── analysis.py  # 📊 Analysis sub-agent
│       └── report.py    # 📝 Report sub-agent
│
├── data/
│   └── sample_docs/     # Drop PDFs or TXT files here for Research Agent
│       └── q3_business_report.txt
│
├── .env.example         # Copy to .env and add your API key
├── .gitignore
├── Dockerfile           # Azure-ready multi-stage build
├── requirements.txt
└── README.md
```

---

## 🧪 Testing

```bash
# Health check
curl http://localhost:8000/health

# Blocking query (uses the included sample document)
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What are the main risks in Q3 performance and what should we do about them?"}'

# Streaming query
curl -X POST http://localhost:8000/api/query/stream \
  -H "Content-Type: application/json" \
  -d '{"question": "Summarise the Q3 revenue performance and key trends."}' \
  --no-buffer
```

**Try these sample questions with the included `q3_business_report.txt`:**
- *"What are the top 3 risks we need to address immediately?"*
- *"Why is customer churn increasing and what should we do?"*
- *"Summarise Q3 revenue performance for the board."*
- *"What is our competitive position against Orion Analytics?"*

---

## ☁️ Deploy to Azure

### Option A — Azure Container Apps (Recommended)

```bash
# 1. Login
az login

# 2. Create resource group
az group create --name rg-ai-operations --location eastus

# 3. Create Container Registry
az acr create --resource-group rg-ai-operations \
  --name aiopassistantacr --sku Basic

# 4. Build & push image
az acr build --registry aiopassistantacr \
  --image ai-operations-assistant:latest .

# 5. Create Container Apps environment
az containerapp env create \
  --name ai-ops-env \
  --resource-group rg-ai-operations \
  --location eastus

# 6. Deploy
az containerapp create \
  --name ai-operations-assistant \
  --resource-group rg-ai-operations \
  --environment ai-ops-env \
  --image aiopassistantacr.azurecr.io/ai-operations-assistant:latest \
  --target-port 8000 \
  --ingress external \
  --registry-server aiopassistantacr.azurecr.io \
  --secrets anthropic-key=YOUR_ANTHROPIC_API_KEY \
  --env-vars ANTHROPIC_API_KEY=secretref:anthropic-key \
             CLAUDE_MODEL=claude-sonnet-4-5 \
  --cpu 1 --memory 2Gi \
  --min-replicas 1 --max-replicas 3
```

### Option B — Azure App Service

```bash
# Build the image locally
docker build -t ai-operations-assistant .

# Run locally to verify
docker run -p 8000:8000 \
  -e ANTHROPIC_API_KEY=your_key_here \
  ai-operations-assistant

# Deploy to App Service
az webapp create \
  --resource-group rg-ai-operations \
  --plan ai-ops-plan \
  --name ai-operations-assistant \
  --deployment-container-image-name ai-operations-assistant:latest

az webapp config appsettings set \
  --resource-group rg-ai-operations \
  --name ai-operations-assistant \
  --settings ANTHROPIC_API_KEY=your_key_here CLAUDE_MODEL=claude-sonnet-4-5
```

---

## 🔮 Roadmap (Phase 2)

- [ ] **ChromaDB memory** — persistent vector store for long-term document search
- [ ] **Tavily web search** — live internet research for the Research Agent
- [ ] **Reflection loop** — Manager reviews Report quality and re-delegates if needed
- [ ] **Next.js frontend** — live agent activity panel with streaming UI
- [ ] **Document upload API** — drag-and-drop PDF ingestion
- [ ] **Conversation history** — multi-turn business conversations

---

## 📄 License

MIT — feel free to use, modify, and deploy.

---

*Built with [FastAPI](https://fastapi.tiangolo.com) · [LangGraph](https://github.com/langchain-ai/langgraph) · [Anthropic Claude](https://anthropic.com)*
