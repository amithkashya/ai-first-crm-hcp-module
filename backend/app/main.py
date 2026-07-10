from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .agent import run_crm_agent
from .config import get_settings
from .db import Base, engine, get_db
from .models import HCP, Interaction
from .schemas import ChatRequest, ChatResponse, HCPOut, InteractionCreate, InteractionOut, InteractionPatch
from .services import create_interaction_record, edit_interaction_record, seed_data


settings = get_settings()
app = FastAPI(title="AI-First CRM HCP Module", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    Base.metadata.create_all(bind=engine)
    db = next(get_db())
    try:
        seed_data(db)
    finally:
        db.close()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "agent": "langgraph", "llm": settings.groq_model}


@app.get("/api/hcps", response_model=list[HCPOut])
def list_hcps(db: Session = Depends(get_db)):
    return db.query(HCP).order_by(HCP.name.asc()).all()


@app.get("/api/interactions", response_model=list[InteractionOut])
def list_interactions(hcp_id: int | None = None, db: Session = Depends(get_db)):
    query = db.query(Interaction).order_by(Interaction.occurred_at.desc())
    if hcp_id:
        query = query.filter(Interaction.hcp_id == hcp_id)
    return query.limit(50).all()


@app.post("/api/interactions", response_model=InteractionOut)
def create_interaction(payload: InteractionCreate, db: Session = Depends(get_db)):
    if not db.get(HCP, payload.hcp_id):
        raise HTTPException(status_code=404, detail="HCP not found")
    return create_interaction_record(db, payload.model_dump())


@app.patch("/api/interactions/{interaction_id}", response_model=InteractionOut)
def patch_interaction(interaction_id: int, payload: InteractionPatch, db: Session = Depends(get_db)):
    interaction = edit_interaction_record(db, interaction_id, payload.model_dump(exclude_unset=True))
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")
    return interaction


@app.post("/api/agent/message", response_model=ChatResponse)
def agent_message(payload: ChatRequest):
    return run_crm_agent(payload.message, payload.hcp_id, payload.rep_id)
