from datetime import datetime, timezone
from typing import Any, Dict

from langsmith import traceable
from sqlalchemy.orm import Session

from app.agents.state import FixoraAgentState
from app.services.rag import answer_knowledge_query

_RAG_TRIGGER_KEYWORDS = (
    "how much",
    "cost",
    "price",
    "charge",
    "charges",
    "fee",
    "fees",
    "estimate",
    "hours",
    "open",
    "timing",
    "policy",
    "spare",
    "warranty",
    "कितना",
    "खर्चा",
    "पैसे",
    "समय",
    "फीस",
)


@traceable(name="rag_lookup_node", tags=["rag-lookup"])
def run_rag_lookup(state: FixoraAgentState, db: Session) -> Dict[str, Any]:
    """Retrieve grounded FAQ / demo price-list context when the customer asks a policy or cost question."""
    now_iso = datetime.now(timezone.utc).isoformat()
    msg = (state.get("customer_message") or "").strip()
    msg_lower = msg.lower()
    trace = list(state.get("execution_trace") or [])

    if not msg or not any(k in msg_lower for k in _RAG_TRIGGER_KEYWORDS):
        trace.append(
            {
                "agent": "rag_lookup",
                "triggered": False,
                "timestamp": now_iso,
            }
        )
        return {"rag_result": None, "execution_trace": trace}

    rag_result = answer_knowledge_query(db, msg)
    trace.append(
        {
            "agent": "rag_lookup",
            "triggered": True,
            "answered": rag_result.get("answered"),
            "escalate_to_human": rag_result.get("escalate_to_human"),
            "confidence": rag_result.get("confidence"),
            "timestamp": now_iso,
        }
    )
    return {"rag_result": rag_result, "execution_trace": trace}

