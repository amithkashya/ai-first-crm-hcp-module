from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from sqlalchemy.orm import Session

from .config import get_settings
from .models import FollowUpTask, HCP, Interaction


PRODUCTS = ["Cardiomet XR", "RespiraClear", "OncoRelief", "NeuroCalm"]
COMPLIANCE_TERMS = ["off-label", "guaranteed cure", "kickback", "gift card", "unapproved"]


def _model() -> ChatGroq | None:
    settings = get_settings()
    if not settings.groq_api_key:
        return None
    return ChatGroq(
        api_key=settings.groq_api_key,
        model=settings.groq_model,
        temperature=0.1,
    )


def _extract_json(text: str) -> dict[str, Any]:
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}


def analyze_notes(raw_notes: str, form_context: dict[str, Any] | None = None) -> dict[str, Any]:
    """Uses Groq when configured; keeps local dev usable without an API key."""
    form_context = form_context or {}
    llm = _model()
    parsed = {}
    if llm:
        try:
            response = llm.invoke(
                [
                    SystemMessage(
                        content=(
                            "You are a life-sciences CRM analyst. Extract compliant, concise CRM fields "
                            "from HCP interaction notes. Return only JSON with keys: summary, sentiment, "
                            "products, topics, objections, opportunities, compliance_flags, next_best_action."
                        )
                    ),
                    HumanMessage(content=json.dumps({"notes": raw_notes, "form_context": form_context}, default=str)),
                ]
            )
            parsed = _extract_json(str(response.content))
        except Exception:
            parsed = {}

    if not parsed:
        parsed = local_note_analysis(raw_notes)

    parsed.setdefault("summary", raw_notes[:240])
    parsed.setdefault("sentiment", form_context.get("sentiment", "Neutral"))
    parsed.setdefault("products", form_context.get("products", []))
    parsed.setdefault("topics", form_context.get("topics", []))
    parsed.setdefault("objections", [])
    parsed.setdefault("opportunities", [])
    parsed.setdefault("compliance_flags", compliance_check(raw_notes))
    parsed.setdefault("next_best_action", "Confirm next clinical question and share approved resources.")
    return parsed


def local_note_analysis(raw_notes: str) -> dict[str, Any]:
    lowered = raw_notes.lower()
    return {
        "summary": raw_notes[:240] + ("..." if len(raw_notes) > 240 else ""),
        "sentiment": "Positive" if any(word in lowered for word in ["interested", "positive", "adopt"]) else "Neutral",
        "products": [product for product in PRODUCTS if product.lower() in lowered],
        "topics": [topic for topic in ["efficacy", "safety", "access", "dosing", "samples"] if topic in lowered],
        "objections": [sentence.strip() for sentence in re.split(r"[.!?]", raw_notes) if "concern" in sentence.lower()],
        "opportunities": [sentence.strip() for sentence in re.split(r"[.!?]", raw_notes) if "interested" in sentence.lower()],
        "compliance_flags": [term for term in COMPLIANCE_TERMS if term in lowered],
        "next_best_action": "Schedule follow-up with approved educational material.",
    }


def compliance_check(text: str) -> list[str]:
    lowered = text.lower()
    return [f"Potential compliance review: '{term}' mentioned" for term in COMPLIANCE_TERMS if term in lowered]


def create_interaction_record(db: Session, payload: dict[str, Any]) -> Interaction:
    notes = payload["raw_notes"]
    samples = payload.get("samples_provided") or []
    if samples and hasattr(samples[0], "model_dump"):
        samples = [sample.model_dump() for sample in samples]

    analysis = analyze_notes(
        notes,
        {
            "sentiment": payload.get("sentiment"),
            "products": payload.get("products", []),
            "topics": payload.get("topics", []),
        },
    )
    flags = sorted(set((analysis.get("compliance_flags") or []) + compliance_check(notes)))

    interaction = Interaction(
        hcp_id=payload["hcp_id"],
        rep_id=payload.get("rep_id", 101),
        interaction_type=payload["interaction_type"],
        occurred_at=payload.get("occurred_at") or datetime.now(timezone.utc),
        duration_minutes=payload.get("duration_minutes"),
        raw_notes=notes,
        summary=analysis["summary"],
        sentiment=analysis.get("sentiment") or payload.get("sentiment", "Neutral"),
        products=payload.get("products") or analysis.get("products", []),
        topics=payload.get("topics") or analysis.get("topics", []),
        samples_provided=samples,
        objections=analysis.get("objections", []),
        opportunities=analysis.get("opportunities", []),
        compliance_flags=flags,
        next_best_action=analysis.get("next_best_action"),
        follow_up_date=payload.get("follow_up_date"),
        follow_up_owner=payload.get("follow_up_owner"),
        source=payload.get("source", "form"),
    )
    db.add(interaction)

    hcp = db.get(HCP, interaction.hcp_id)
    if hcp:
        hcp.last_interaction_at = interaction.occurred_at

    db.commit()
    db.refresh(interaction)
    return interaction


def edit_interaction_record(db: Session, interaction_id: int, updates: dict[str, Any]) -> Interaction | None:
    interaction = db.get(Interaction, interaction_id)
    if not interaction:
        return None

    for key, value in updates.items():
        if value is not None and hasattr(interaction, key):
            if key == "samples_provided" and value and hasattr(value[0], "model_dump"):
                value = [sample.model_dump() for sample in value]
            setattr(interaction, key, value)

    if "raw_notes" in updates and updates["raw_notes"]:
        analysis = analyze_notes(updates["raw_notes"], {"products": interaction.products, "topics": interaction.topics})
        interaction.summary = analysis["summary"]
        interaction.objections = analysis.get("objections", [])
        interaction.opportunities = analysis.get("opportunities", [])
        interaction.compliance_flags = sorted(set(analysis.get("compliance_flags", []) + compliance_check(updates["raw_notes"])))
        interaction.next_best_action = analysis.get("next_best_action")

    db.commit()
    db.refresh(interaction)
    return interaction


def schedule_follow_up_task(
    db: Session,
    hcp_id: int,
    owner: str,
    due_date: date,
    description: str,
    task_type: str = "Clinical follow-up",
    interaction_id: int | None = None,
) -> FollowUpTask:
    task = FollowUpTask(
        hcp_id=hcp_id,
        interaction_id=interaction_id,
        owner=owner,
        due_date=due_date,
        task_type=task_type,
        description=description,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def get_hcp_profile(db: Session, hcp_id: int) -> dict[str, Any] | None:
    hcp = db.get(HCP, hcp_id)
    if not hcp:
        return None
    return {
        "id": hcp.id,
        "name": hcp.name,
        "specialty": hcp.specialty,
        "institution": hcp.institution,
        "city": hcp.city,
        "segment": hcp.segment,
        "preferred_channel": hcp.preferred_channel,
        "consent_status": hcp.consent_status,
        "last_interaction_at": hcp.last_interaction_at.isoformat() if hcp.last_interaction_at else None,
    }


def get_interaction_history(db: Session, hcp_id: int, limit: int = 5) -> list[dict[str, Any]]:
    rows = (
        db.query(Interaction)
        .filter(Interaction.hcp_id == hcp_id)
        .order_by(Interaction.occurred_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": row.id,
            "type": row.interaction_type,
            "occurred_at": row.occurred_at.isoformat(),
            "summary": row.summary,
            "next_best_action": row.next_best_action,
        }
        for row in rows
    ]


def recommend_next_best_action(db: Session, hcp_id: int) -> str:
    profile = get_hcp_profile(db, hcp_id)
    history = get_interaction_history(db, hcp_id, limit=3)
    if not profile:
        return "HCP not found."
    if history and "access" in history[0]["summary"].lower():
        return "Share approved access support material and schedule a reimbursement discussion."
    if profile["segment"] == "A":
        return "Prioritize an in-person clinical update with approved efficacy data."
    return "Use the preferred channel to confirm needs and offer approved education."


def seed_data(db: Session) -> None:
    if db.query(HCP).count():
        return
    db.add_all(
        [
            HCP(
                name="Dr. Asha Mehta",
                specialty="Cardiology",
                institution="Apollo Heart Institute",
                city="Mumbai",
                segment="A",
                preferred_channel="In-person",
                consent_status="Consented",
            ),
            HCP(
                name="Dr. Rohan Iyer",
                specialty="Pulmonology",
                institution="CityCare Medical Center",
                city="Bengaluru",
                segment="B",
                preferred_channel="WhatsApp",
                consent_status="Consented",
            ),
            HCP(
                name="Dr. Neha Kapoor",
                specialty="Oncology",
                institution="Metro Cancer Clinic",
                city="Delhi",
                segment="A",
                preferred_channel="Email",
                consent_status="Restricted",
            ),
        ]
    )
    db.commit()
