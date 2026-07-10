from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from .config import get_settings
from .db import SessionLocal
from .services import (
    compliance_check,
    create_interaction_record,
    edit_interaction_record,
    get_hcp_profile,
    get_interaction_history,
    recommend_next_best_action,
    schedule_follow_up_task,
)


SYSTEM_PROMPT = """
You are the AI-first HCP CRM copilot for a life-sciences field representative.
Your job is to help the rep capture accurate, compliant interaction records.

Use tools whenever the user wants to log, edit, inspect, or plan work. Never invent
interaction IDs. Keep replies concise and field-ready. If the notes contain risky
language, surface the compliance review flag without giving legal advice.
"""


class CRMGraphState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]


def _parse_datetime(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)


@tool
def log_interaction(
    hcp_id: int,
    rep_id: int,
    interaction_type: str,
    raw_notes: str,
    occurred_at: str | None = None,
    duration_minutes: int | None = None,
    products: list[str] | None = None,
    topics: list[str] | None = None,
    samples_provided: list[dict[str, Any]] | None = None,
    sentiment: str = "Neutral",
    follow_up_date: str | None = None,
    follow_up_owner: str | None = None,
) -> dict[str, Any]:
    """Create an HCP interaction log, using the LLM to summarize and extract CRM fields."""
    db = SessionLocal()
    try:
        interaction = create_interaction_record(
            db,
            {
                "hcp_id": hcp_id,
                "rep_id": rep_id,
                "interaction_type": interaction_type,
                "occurred_at": _parse_datetime(occurred_at),
                "duration_minutes": duration_minutes,
                "raw_notes": raw_notes,
                "products": products or [],
                "topics": topics or [],
                "samples_provided": samples_provided or [],
                "sentiment": sentiment,
                "follow_up_date": _parse_date(follow_up_date),
                "follow_up_owner": follow_up_owner,
                "source": "chat",
            },
        )
        return {
            "interaction_id": interaction.id,
            "summary": interaction.summary,
            "compliance_flags": interaction.compliance_flags,
            "next_best_action": interaction.next_best_action,
        }
    finally:
        db.close()


@tool
def edit_interaction(interaction_id: int, updates: dict[str, Any]) -> dict[str, Any]:
    """Modify a logged interaction and re-run summarization/extraction if notes changed."""
    db = SessionLocal()
    try:
        if "occurred_at" in updates and isinstance(updates["occurred_at"], str):
            updates["occurred_at"] = _parse_datetime(updates["occurred_at"])
        if "follow_up_date" in updates and isinstance(updates["follow_up_date"], str):
            updates["follow_up_date"] = _parse_date(updates["follow_up_date"])
        interaction = edit_interaction_record(db, interaction_id, updates)
        if not interaction:
            return {"error": f"Interaction {interaction_id} was not found."}
        return {
            "interaction_id": interaction.id,
            "summary": interaction.summary,
            "updated_at": interaction.updated_at.isoformat(),
            "compliance_flags": interaction.compliance_flags,
        }
    finally:
        db.close()


@tool
def fetch_hcp_profile(hcp_id: int) -> dict[str, Any]:
    """Fetch HCP profile, consent, segment, specialty, institution, and preferred channel."""
    db = SessionLocal()
    try:
        return get_hcp_profile(db, hcp_id) or {"error": f"HCP {hcp_id} was not found."}
    finally:
        db.close()


@tool
def retrieve_interaction_history(hcp_id: int, limit: int = 5) -> list[dict[str, Any]]:
    """Return recent HCP interaction history so the rep has field context."""
    db = SessionLocal()
    try:
        return get_interaction_history(db, hcp_id, limit)
    finally:
        db.close()


@tool
def schedule_follow_up(
    hcp_id: int,
    owner: str,
    due_date: str,
    description: str,
    task_type: str = "Clinical follow-up",
    interaction_id: int | None = None,
) -> dict[str, Any]:
    """Create a follow-up task tied to the HCP and optionally to an interaction."""
    db = SessionLocal()
    try:
        task = schedule_follow_up_task(
            db,
            hcp_id=hcp_id,
            owner=owner,
            due_date=_parse_date(due_date) or date.today(),
            description=description,
            task_type=task_type,
            interaction_id=interaction_id,
        )
        return {"task_id": task.id, "status": task.status, "due_date": task.due_date.isoformat()}
    finally:
        db.close()


@tool
def suggest_next_best_action(hcp_id: int) -> dict[str, str]:
    """Recommend the next compliant sales action based on HCP profile and interaction history."""
    db = SessionLocal()
    try:
        return {"next_best_action": recommend_next_best_action(db, hcp_id)}
    finally:
        db.close()


@tool
def run_compliance_check(text: str) -> dict[str, list[str]]:
    """Check interaction text for terms that should be reviewed before submission."""
    return {"flags": compliance_check(text)}


CRM_TOOLS = [
    log_interaction,
    edit_interaction,
    fetch_hcp_profile,
    retrieve_interaction_history,
    schedule_follow_up,
    suggest_next_best_action,
    run_compliance_check,
]


def _build_graph():
    settings = get_settings()
    if not settings.groq_api_key:
        return None

    llm = ChatGroq(
        api_key=settings.groq_api_key,
        model=settings.groq_model,
        temperature=0.1,
    ).bind_tools(CRM_TOOLS)

    def assistant(state: CRMGraphState):
        return {"messages": [llm.invoke(state["messages"])]}

    def route_tools(state: CRMGraphState):
        last_message = state["messages"][-1]
        return "tools" if getattr(last_message, "tool_calls", None) else END

    graph = StateGraph(CRMGraphState)
    graph.add_node("assistant", assistant)
    graph.add_node("tools", ToolNode(CRM_TOOLS))
    graph.set_entry_point("assistant")
    graph.add_conditional_edges("assistant", route_tools, {"tools": "tools", END: END})
    graph.add_edge("tools", "assistant")
    return graph.compile()


def _fallback_reply(message: str, hcp_id: int | None, rep_id: int) -> dict[str, Any]:
    return {
        "reply": (
            "The LangGraph agent is wired, but GROQ_API_KEY is not set. "
            "Add a Groq token in backend/.env to enable gemma2-9b-it tool calling. "
            f"Draft context received for HCP {hcp_id or 'unspecified'} and rep {rep_id}: {message}"
        ),
        "tool_activity": [],
    }


def run_crm_agent(message: str, hcp_id: int | None, rep_id: int) -> dict[str, Any]:
    graph = _build_graph()
    if graph is None:
        return _fallback_reply(message, hcp_id, rep_id)

    contextual_message = {
        "rep_id": rep_id,
        "active_hcp_id": hcp_id,
        "user_message": message,
        "instruction": (
            "When logging an interaction, use active_hcp_id if the user does not name another HCP. "
            "Ask one short clarification only if a required field is missing."
        ),
    }
    try:
        result = graph.invoke(
            {
                "messages": [
                    SystemMessage(content=SYSTEM_PROMPT),
                    HumanMessage(content=json.dumps(contextual_message)),
                ]
            }
        )
    except Exception:
        return {
            "reply": (
                "The LangGraph agent reached Groq but the LLM request failed. "
                "Check that backend/.env has a valid GROQ_API_KEY, then restart the backend."
            ),
            "tool_activity": [],
        }
    messages = result["messages"]
    tool_activity = [
        getattr(message_item, "name", "tool")
        for message_item in messages
        if message_item.__class__.__name__ == "ToolMessage"
    ]
    return {"reply": str(messages[-1].content), "tool_activity": tool_activity}
