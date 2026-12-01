from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .database import get_session, init_db, list_sessions
from .scenarios import list_scenarios

app = FastAPI(
    title="Negotia AI Backend",
    description="Multi-Agent Negotiation Simulator API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()


@app.get("/")
def home():
    return {
        "message": "Negotia AI Backend is running",
        "status": "success",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "Negotia AI",
        "database": "sqlite (negotia.db)",
    }


@app.get("/scenarios")
def get_available_scenarios():
    return {"scenarios": list_scenarios()}


@app.get("/sessions")
def get_saved_sessions():
    return {"sessions": list_sessions()}


@app.get("/sessions/{session_id}")
def get_saved_session_detail(session_id: str):
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session