import hashlib
import re
from typing import Any, Dict, List, Optional

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.retrievers import BaseRetriever
from langchain_text_splitters import RecursiveCharacterTextSplitter
import numpy as np
from pydantic import Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import KnowledgeDocument


_SYNONYMS = {
    "price": ["cost", "rate", "charge", "charges", "fee", "fees", "estimate", "खर्चा", "कीमत", "पैसे"],
    "cost": ["price", "charge", "charges", "fee", "estimate", "rate", "खर्चा", "कितना"],
    "washing": ["washer", "laundry", "वाशिंग"],
    "refrigerator": ["fridge", "freezer", "फ्रिज"],
    "ac": ["air conditioner", "split", "cooling", "एसी"],
    "hours": ["time", "open", "timing", "morning", "evening", "बजे"],
    "reschedule": ["change", "move", "postpone", "रीशेड्यूल"],
    "spare": ["parts", "part", "component"],
}


def _expand_tokens(text: str) -> List[str]:
    cleaned = re.sub(r"[^\w\s\u0900-\u097F₹]", " ", text.lower())
    words = [w for w in cleaned.split() if len(w) >= 2]
    expanded = list(words)
    for w in words:
        for syn in _SYNONYMS.get(w, []):
            expanded.extend(syn.split())
    # Character trigrams help match inflections and bilingual forms
    trigrams: List[str] = []
    for w in words:
        if len(w) >= 3:
            for i in range(len(w) - 2):
                trigrams.append(w[i : i + 3])
    return expanded + trigrams


class DeterministicLocalEmbeddings(Embeddings):
    """
    Deterministic normalized feature-hashing embeddings (zero external API keys required).
    Used by default or when external embedding provider credentials are absent.
    """

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def _embed_one(self, text: str) -> List[float]:
        vec = np.zeros(self.dim, dtype=np.float32)
        for token in _expand_tokens(text):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % self.dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec = vec / norm
        return vec.tolist()

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._embed_one(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._embed_one(text)


def get_embedding_provider() -> Embeddings:
    settings = get_settings()
    if settings.LLM_PROVIDER == "openai" and settings.OPENAI_API_KEY:
        try:
            from langchain_openai import OpenAIEmbeddings  # type: ignore

            return OpenAIEmbeddings(
                model=settings.OPENAI_EMBEDDING_MODEL,
                api_key=settings.OPENAI_API_KEY,
            )
        except Exception:
            pass
    elif settings.LLM_PROVIDER == "ollama":
        try:
            from langchain_ollama import OllamaEmbeddings  # type: ignore

            return OllamaEmbeddings(
                model=settings.OLLAMA_MODEL,
                base_url=settings.OLLAMA_BASE_URL,
            )
        except Exception:
            pass
    return DeterministicLocalEmbeddings()


class FixoraKnowledgeRetriever(BaseRetriever):
    """LangChain BaseRetriever backed by embedded knowledge chunks from PostgreSQL."""

    docs: List[Document] = Field(default_factory=list)
    doc_vectors: List[List[float]] = Field(default_factory=list)
    embeddings: Any = Field(default=None)
    top_k: int = 3

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: Optional[CallbackManagerForRetrieverRun] = None,
    ) -> List[Document]:
        if not self.docs:
            return []
        q_vec = np.array(self.embeddings.embed_query(query), dtype=np.float32)
        scored: List[tuple[float, Document]] = []
        for doc, d_vec_list in zip(self.docs, self.doc_vectors):
            d_vec = np.array(d_vec_list, dtype=np.float32)
            denom = float(np.linalg.norm(q_vec) * np.linalg.norm(d_vec))
            sim = float(np.dot(q_vec, d_vec) / denom) if denom > 0 else 0.0
            # Keyword overlap boost for crisp short-FAQ precision
            q_words = set(re.findall(r"[a-z0-9\u0900-\u097F]+", query.lower()))
            d_words = set(re.findall(r"[a-z0-9\u0900-\u097F]+", doc.page_content.lower()))
            overlap = len(q_words & d_words) / max(len(q_words), 1)
            combined = 0.65 * sim + 0.35 * overlap
            doc_copy = Document(
                page_content=doc.page_content,
                metadata={**doc.metadata, "score": round(combined, 4)},
            )
            scored.append((combined, doc_copy))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [doc for _, doc in scored[: self.top_k]]


def build_retriever_from_db(db: Session, top_k: int = 3) -> FixoraKnowledgeRetriever:
    rows = db.query(KnowledgeDocument).order_by(KnowledgeDocument.id).all()
    raw_docs = [
        Document(
            page_content=f"{row.title}\n{row.content}",
            metadata={
                "doc_id": row.id,
                "title": row.title,
                "category": row.category,
                "is_demo_only": row.is_demo_only,
            },
        )
        for row in rows
    ]
    splitter = RecursiveCharacterTextSplitter(chunk_size=360, chunk_overlap=40)
    chunks = splitter.split_documents(raw_docs) if raw_docs else []
    embeddings = get_embedding_provider()
    vectors = embeddings.embed_documents([c.page_content for c in chunks]) if chunks else []
    return FixoraKnowledgeRetriever(
        docs=chunks,
        doc_vectors=vectors,
        embeddings=embeddings,
        top_k=top_k,
    )


def answer_knowledge_query(db: Session, question: str) -> Dict[str, Any]:
    """
    Execute LangChain RAG retrieval with strict anti-hallucination gating.
    Exact repair estimates for undiagnosed faults are never fabricated and trigger human handoff.
    """
    q_lower = question.lower()
    retriever = build_retriever_from_db(db, top_k=3)
    retrieved = retriever.invoke(question)
    sources = [
        {
            "doc_id": d.metadata.get("doc_id"),
            "title": d.metadata.get("title"),
            "category": d.metadata.get("category"),
            "is_demo_only": d.metadata.get("is_demo_only", True),
            "score": d.metadata.get("score", 0.0),
            "excerpt": d.page_content,
        }
        for d in retrieved
    ]

    top_score = float(sources[0]["score"]) if sources else 0.0

    # Critical business guardrail (Test Case 7):
    # Distinguish known demo starting/visit charges from exact repair cost estimates.
    exact_cost_patterns = (
        "how much will the repair cost",
        "exact repair cost",
        "total repair cost",
        "exact cost",
        "final cost",
        "how much will it cost",
        "repair cost",
        "कितना खर्चा",
        "कुल खर्च",
        "कितने पैसे",
    )
    asks_exact_repair_cost = any(p in q_lower for p in exact_cost_patterns)

    if asks_exact_repair_cost:
        return {
            "question": question,
            "answered": False,
            "answer": (
                "Demo-only standard charges: Inspection visit is ₹199, and starting labor charges are "
                "Washing Machine from ₹399, Refrigerator from ₹499, and AC from ₹599 (spare parts extra). "
                "However, the exact final repair cost cannot be confirmed before physical diagnosis. "
                "I am escalating this to a human coordinator who will confirm your estimate."
            ),
            "confidence": round(top_score, 3),
            "escalate_to_human": True,
            "escalation_reason": "Customer asked for an exact repair cost estimate, which requires diagnosis and human coordinator confirmation (RAG no-exact-answer).",
            "sources": sources,
        }

    if not sources or top_score < 0.16:
        return {
            "question": question,
            "answered": False,
            "answer": (
                "I could not find a verified answer in the Fixora knowledge base for this question. "
                "A human support coordinator will review and follow up with you."
            ),
            "confidence": round(top_score, 3),
            "escalate_to_human": True,
            "escalation_reason": "No reliable match found in RAG FAQ/price knowledge base.",
            "sources": sources,
        }

    top_excerpt = sources[0]["excerpt"]
    return {
        "question": question,
        "answered": True,
        "answer": f"From Fixora Knowledge Base ({sources[0]['title']}): {top_excerpt}",
        "confidence": round(top_score, 3),
        "escalate_to_human": False,
        "escalation_reason": None,
        "sources": sources,
    }

