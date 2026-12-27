from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.models import KnowledgeDocument, User
from app.db.postgres import get_db
from app.schemas.operations import (
    KnowledgeDocCreate,
    KnowledgeDocOut,
    KnowledgeDocUpdate,
    RagQueryRequest,
    RagQueryResponse,
)
from app.services.rag import answer_knowledge_query

router = APIRouter(prefix="/knowledge-base", tags=["Knowledge Base"])


@router.get("", response_model=List[KnowledgeDocOut])
def list_knowledge_docs(
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(KnowledgeDocument)
    if category:
        q = q.filter(KnowledgeDocument.category == category)
    return q.order_by(KnowledgeDocument.category, KnowledgeDocument.id).all()


@router.post("", response_model=KnowledgeDocOut, status_code=201)
def create_knowledge_doc(
    payload: KnowledgeDocCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    doc = KnowledgeDocument(
        title=payload.title,
        category=payload.category,
        content=payload.content,
        is_demo_only=payload.is_demo_only,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@router.patch("/{doc_id}", response_model=KnowledgeDocOut)
def update_knowledge_doc(
    doc_id: int,
    payload: KnowledgeDocUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    doc = db.query(KnowledgeDocument).filter(KnowledgeDocument.id == doc_id).first()
    if doc is None:
        raise HTTPException(status_code=404, detail="Knowledge document not found")
    if payload.title is not None:
        doc.title = payload.title
    if payload.category is not None:
        doc.category = payload.category
    if payload.content is not None:
        doc.content = payload.content
    db.commit()
    db.refresh(doc)
    return doc


@router.post("/query", response_model=RagQueryResponse)
def query_knowledge_base(
    payload: RagQueryRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return RagQueryResponse(**answer_knowledge_query(db, payload.question))

