from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class HCPOut(BaseModel):
    id: int
    name: str
    specialty: str
    institution: str
    city: str
    segment: str
    preferred_channel: str
    consent_status: str
    last_interaction_at: datetime | None = None

    model_config = {"from_attributes": True}


class SampleProvided(BaseModel):
    product: str
    quantity: int = Field(ge=0)


class InteractionCreate(BaseModel):
    hcp_id: int
    rep_id: int = 101
    interaction_type: str
    occurred_at: datetime
    duration_minutes: int | None = Field(default=None, ge=0)
    raw_notes: str = Field(min_length=3)
    products: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    samples_provided: list[SampleProvided] = Field(default_factory=list)
    sentiment: str = "Neutral"
    follow_up_date: date | None = None
    follow_up_owner: str | None = None
    source: str = "form"


class InteractionPatch(BaseModel):
    interaction_type: str | None = None
    occurred_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=0)
    raw_notes: str | None = None
    products: list[str] | None = None
    topics: list[str] | None = None
    samples_provided: list[SampleProvided] | None = None
    sentiment: str | None = None
    follow_up_date: date | None = None
    follow_up_owner: str | None = None


class InteractionOut(BaseModel):
    id: int
    hcp_id: int
    rep_id: int
    interaction_type: str
    occurred_at: datetime
    duration_minutes: int | None = None
    raw_notes: str
    summary: str
    sentiment: str
    products: list[str]
    topics: list[str]
    samples_provided: list[dict[str, Any]]
    objections: list[str]
    opportunities: list[str]
    compliance_flags: list[str]
    next_best_action: str | None = None
    follow_up_date: date | None = None
    follow_up_owner: str | None = None
    source: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ChatRequest(BaseModel):
    message: str = Field(min_length=2)
    hcp_id: int | None = None
    rep_id: int = 101


class ChatResponse(BaseModel):
    reply: str
    tool_activity: list[str] = []
