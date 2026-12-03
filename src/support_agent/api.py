"""FastAPI backend and static chat UI."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from support_agent import db
from support_agent.agent import SupportAgent
from support_agent.app import build_agent

STATIC = Path(__file__).parent / "static"


class ChatRequest(BaseModel):
    customer: str = Field(description="Signed-in customer's email (demo: pick from /api/customers)")
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    pending_confirmation: str | None
    tool_calls: list[dict]
    outcome: str


def create_app(agent: SupportAgent | None = None) -> FastAPI:
    app = FastAPI(title="Support agent reference")
    app.state.agent = agent or build_agent()

    @app.get("/healthz")
    def healthz() -> dict:
        return {"ok": True, "provider": app.state.agent.provider.name}

    @app.get("/api/customers")
    def customers() -> list[dict]:
        return [{"email": e, "name": n} for e, n in db.CUSTOMERS]

    @app.post("/api/chat", response_model=ChatResponse)
    def chat(req: ChatRequest) -> ChatResponse:
        if req.customer not in {e for e, _ in db.CUSTOMERS}:
            raise HTTPException(401, "unknown customer")
        try:
            result = app.state.agent.handle(req.customer, req.message, req.conversation_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(403, str(exc)) from exc
        return ChatResponse(**result.__dict__)

    @app.get("/api/traces/{conversation_id}")
    def trace(conversation_id: str) -> dict:
        try:
            app.state.agent._conversation(conversation_id, "__probe__")
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except PermissionError:
            pass
        data = app.state.agent.traces.load(conversation_id)
        if data is None:
            raise HTTPException(404, "trace not found")
        return data

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    return app


app = create_app()
