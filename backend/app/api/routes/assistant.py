from __future__ import annotations

import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.datasets import get_owned_dataset
from app.core.database import ChatMessage, Conversation, SavedQuery, User, UserSettings, get_db
from app.core.security import decrypt_secret
from app.models.schemas import AskQuestionRequest, SaveQueryRequest
from app.services.ai_assistant import ask_business_question

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


def _serialize_message(m: ChatMessage) -> dict:
    return {
        "id": m.id,
        "role": m.role,
        "content": m.content,
        "sql_query": m.sql_query,
        "chart": json.loads(m.chart_spec_json) if m.chart_spec_json else None,
        "rows": json.loads(m.data_preview_json) if m.data_preview_json else [],
        "insights": json.loads(m.insights_json) if m.insights_json else [],
        "error_text": m.error_text,
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }


@router.get("/conversations")
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Conversation)
        .filter(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    return {
        "conversations": [
            {
                "id": c.id,
                "dataset_id": c.dataset_id,
                "title": c.title,
                "created_at": c.created_at.isoformat() if c.created_at else None,
                "updated_at": c.updated_at.isoformat() if c.updated_at else None,
            }
            for c in rows
        ]
    }


@router.post("/conversations")
def create_conversation(
    dataset_id: str | None = None,
    title: str = "New Analysis",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = Conversation(user_id=user.id, dataset_id=dataset_id, title=title[:250])
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {"conversation": {"id": conv.id, "dataset_id": conv.dataset_id, "title": conv.title}}


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id, Conversation.user_id == user.id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.conversation_id == conv.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return {
        "conversation": {"id": conv.id, "dataset_id": conv.dataset_id, "title": conv.title},
        "messages": [_serialize_message(m) for m in msgs],
    }


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id, Conversation.user_id == user.id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"ok": True}


@router.post("/ask")
def ask_question(req: AskQuestionRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ds = get_owned_dataset(req.dataset_id, user, db)
    schema = json.loads(ds.schema_json or "[]")
    roles = json.loads(ds.profile_json or "{}").get("roles", {})

    conv = None
    if req.conversation_id:
        conv = db.query(Conversation).filter(Conversation.id == req.conversation_id, Conversation.user_id == user.id).first()
    if not conv:
        title = req.question.strip()[:64] + ("..." if len(req.question.strip()) > 64 else "")
        conv = Conversation(user_id=user.id, dataset_id=ds.id, title=title)
        db.add(conv)
        db.commit()
        db.refresh(conv)

    prior_msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.conversation_id == conv.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    history = [{"role": m.role, "content": m.content} for m in prior_msgs]

    user_msg = ChatMessage(conversation_id=conv.id, role="user", content=req.question.strip())
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    settings = db.query(UserSettings).filter(UserSettings.user_id == user.id).first()
    ai_config = {
        "ai_provider": settings.ai_provider if settings else "local",
        "ai_model": settings.ai_model if settings else "gemini-2.5-flash",
        "api_key": decrypt_secret(settings.encrypted_api_key) if settings else None,
        "ai_endpoint": settings.ai_endpoint if settings else None,
    }

    res = ask_business_question(
        question=req.question.strip(),
        table_name=ds.table_name,
        parquet_path=Path(ds.parquet_path),
        schema=schema,
        roles=roles,
        history=history,
        ai_config=ai_config,
    )

    ai_msg = ChatMessage(
        id=str(uuid.uuid4()),
        conversation_id=conv.id,
        role="assistant",
        content=res["answer"],
        sql_query=res.get("sql"),
        chart_spec_json=json.dumps(res["chart"]) if res.get("chart") else None,
        data_preview_json=json.dumps(res.get("rows", [])),
        insights_json=json.dumps(res.get("insights", [])),
        error_text=res.get("provider_notice"),
    )
    db.add(ai_msg)
    conv.dataset_id = ds.id
    db.commit()
    db.refresh(ai_msg)

    return {
        "conversation_id": conv.id,
        "conversation_title": conv.title,
        "user_message": _serialize_message(user_msg),
        "assistant_message": _serialize_message(ai_msg),
        "mode": res.get("mode"),
        "execution_ms": res.get("execution_ms"),
        "provider_notice": res.get("provider_notice"),
    }


@router.get("/saved-queries")
def list_saved_queries(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(SavedQuery).filter(SavedQuery.user_id == user.id).order_by(SavedQuery.created_at.desc()).all()
    return {
        "saved_queries": [
            {
                "id": q.id,
                "dataset_id": q.dataset_id,
                "title": q.title,
                "question": q.question,
                "sql_query": q.sql_query,
                "created_at": q.created_at.isoformat() if q.created_at else None,
            }
            for q in rows
        ]
    }


@router.post("/saved-queries")
def create_saved_query(req: SaveQueryRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sq = SavedQuery(
        user_id=user.id,
        dataset_id=req.dataset_id,
        title=req.title.strip(),
        question=req.question.strip(),
        sql_query=req.sql_query,
    )
    db.add(sq)
    db.commit()
    db.refresh(sq)
    return {"saved_query": {"id": sq.id, "title": sq.title, "question": sq.question, "sql_query": sq.sql_query}}


@router.delete("/saved-queries/{query_id}")
def delete_saved_query(query_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sq = db.query(SavedQuery).filter(SavedQuery.id == query_id, SavedQuery.user_id == user.id).first()
    if not sq:
        raise HTTPException(status_code=404, detail="Saved query not found.")
    db.delete(sq)
    db.commit()
    return {"ok": True}
