"""
Pydantic schemas for request/response validation.
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any


class QuestionRequest(BaseModel):
    question: str = Field(..., description="The business question to analyze")
    context: Optional[str] = Field(None, description="Optional additional context")

    model_config = {
        "json_schema_extra": {
            "example": {
                "question": "What are the main risks in our Q3 business performance?",
                "context": "We are a mid-size SaaS company targeting enterprise clients.",
            }
        }
    }


class QueryResponse(BaseModel):
    question: str
    routing_plan: Dict[str, Any]
    research_findings: str
    analysis_results: Dict[str, Any]
    final_report: str
    current_step: str
    errors: List[str]


class HealthResponse(BaseModel):
    status: str
    model: str
    version: str
