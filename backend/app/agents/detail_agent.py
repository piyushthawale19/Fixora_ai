from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional

from langchain_core.prompts import ChatPromptTemplate
from langsmith import traceable

from app.agents.llm_provider import get_chat_model
from app.agents.state import FixoraAgentState
from app.core.config import get_settings
from app.schemas.agents import ExtractedCustomerDetails
from app.schemas.operations import STANDARD_SLOTS

_URGENT_SAFETY_KEYWORDS = (
    "burning smell",
    "burning",
    "smoke",
    "sparks",
    "sparking",
    "fire",
    "short circuit",
    "electric shock",
    "gas leak",
    "जलने की बदबू",
    "बदबू",
    "धुआं",
    "चिंगारी",
    "आग",
)

_AMBIGUOUS_TIME_KEYWORDS = (
    "after lunch",
    "sometime",
    "maybe",
    "probably",
    "whenever",
    "anytime after",
    "around afternoon",
    "later",
    "कभी भी",
    "देखते हैं",
    "शायद",
    "दोपहर बाद",
)

_APPLIANCE_PATTERNS = {
    "Washing Machine": ("washing machine", "washer", "spin", "drain", "वाशिंग मशीन"),
    "Refrigerator": ("refrigerator", "fridge", "freezer", "cooling", "फ्रिज", "फ्रीज़र"),
    "AC": ("ac", "air conditioner", "split ac", "stabilizer", "एसी"),
    "Microwave": ("microwave", "oven", "turntable", "माइक्रोवेव"),
    "Dishwasher": ("dishwasher", "डिशवॉशर"),
}

_SLOT_ALIASES = [
    (r"\b10(?::00)?\s*(?:am|pm)?\s*(?:to|-)\s*12(?::00)?\s*(?:am|pm)?\b", "10:00-12:00"),
    (r"\b12(?::00)?\s*(?:am|pm)?\s*(?:to|-)\s*(?:14|2)(?::00)?\s*(?:am|pm)?\b", "12:00-14:00"),
    (r"\b(?:14|2)(?::00)?\s*(?:am|pm)?\s*(?:to|-)\s*(?:16|4)(?::00)?\s*(?:am|pm)?\b", "14:00-16:00"),
    (r"\b(?:16|4)(?::00)?\s*(?:am|pm)?\s*(?:to|-)\s*(?:18|6)(?::00)?\s*(?:am|pm)?\b", "16:00-18:00"),
    (r"\b10:00-12:00\b", "10:00-12:00"),
    (r"\b12:00-14:00\b", "12:00-14:00"),
    (r"\b14:00-16:00\b", "14:00-16:00"),
    (r"\b16:00-18:00\b", "16:00-18:00"),
    (r"(?:सुबह\s*10|10\s*से\s*12)", "10:00-12:00"),
    (r"(?:दोपहर\s*12|12\s*से\s*2)", "12:00-14:00"),
    (r"(?:दोपहर\s*2|2\s*से\s*4)", "14:00-16:00"),
    (r"(?:शाम\s*4|4\s*से\s*6)", "16:00-18:00"),
]


def _detect_language(text: str, fallback: str) -> str:
    if re.search(r"[\u0900-\u097F]", text):
        return "Hindi"
    if fallback in ("English", "Hindi"):
        return fallback
    return "English"


def _extract_appliance(text_lower: str, existing: str) -> str:
    for canonical, keywords in _APPLIANCE_PATTERNS.items():
        if any(k in text_lower for k in keywords):
            return canonical
    return existing


def _extract_slot(text_lower: str, calling_outcome: str, existing_slot: str) -> tuple[Optional[str], bool]:
    # Never invent a slot when ambiguous phrasing is used
    if any(k in text_lower for k in _AMBIGUOUS_TIME_KEYWORDS):
        return None, True

    for pattern, slot_id in _SLOT_ALIASES:
        if re.search(pattern, text_lower):
            return slot_id, False

    # Also catch explicit invalid/out-of-hours slot mentions like "18:00-20:00" or "8 to 10 pm"
    explicit_range = re.search(r"\b(\d{1,2}(?::\d{2})?\s*[-to]+\s*\d{1,2}(?::\d{2})?)\b", text_lower)
    if explicit_range:
        raw = explicit_range.group(1)
        if raw in STANDARD_SLOTS:
            return raw, False

    if calling_outcome == "confirmed_dtmf":
        return existing_slot, False
    return None, False


def _extract_landmark(text: str, existing_landmark: str) -> Optional[str]:
    patterns = [
        r"(?:landmark(?:\s+is)?|near|opposite|behind|next to)\s+([^.,;\n]+)",
        r"(?:लैंडमार्क\s*(?:है)?|के पास|के सामने)\s*([^.,।\n]+)",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            candidate = m.group(0).strip(" .,।")
            if len(candidate) >= 4:
                return candidate
    return existing_landmark or None


@traceable(name="detail_agent_node", tags=["detail-agent"])
def run_detail_agent(state: FixoraAgentState) -> Dict[str, Any]:
    """
    Agent 2: Detail Agent.
    Extracts structured Pydantic details in Hindi/English, flags ambiguous slots without inventing them,
    and immediately detects urgent safety issues (e.g., burning smell / smoke).
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    settings = get_settings()
    service_date = state.get("service_date") or settings.get_service_date().isoformat()
    msg = (state.get("customer_message") or "").strip()
    msg_lower = msg.lower()
    calling_outcome = state.get("calling_outcome", "confirmed_dtmf")
    fallback_lang = state.get("requested_language") or state.get("customer_language") or "English"
    language = _detect_language(msg, fallback_lang)

    # Execute LangChain prompt + model invocation across both live and deterministic mock providers
    llm_details: Optional[ExtractedCustomerDetails] = None
    chat_model, model_label = get_chat_model()
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Extract Fixora home appliance repair visit details into the exact schema. "
                "Valid slots are ONLY 10:00-12:00, 12:00-14:00, 14:00-16:00, 16:00-18:00. "
                "Never invent a slot if the time is vague. Service date is {service_date}.",
            ),
            ("human", "{customer_message}"),
        ]
    )
    if msg:
        if model_label != "mock:deterministic":
            try:
                structured_llm = chat_model.with_structured_output(ExtractedCustomerDetails)
                chain = prompt | structured_llm
                llm_details = chain.invoke({"customer_message": msg, "service_date": service_date})
            except Exception:
                llm_details = None
        else:
            # Invoke the deterministic LangChain BaseChatModel so LangChain/LangSmith traces remain active offline
            (prompt | chat_model).invoke({"customer_message": msg, "service_date": service_date})

    appliance = (
        llm_details.appliance
        if llm_details and llm_details.appliance
        else _extract_appliance(msg_lower, state.get("appliance", "Appliance"))
    )
    is_urgent = any(k in msg_lower for k in _URGENT_SAFETY_KEYWORDS) or (
        llm_details is not None and llm_details.urgency == "urgent"
    )
    slot_id, is_ambiguous_time = _extract_slot(
        msg_lower, calling_outcome, state.get("existing_slot_id", "10:00-12:00")
    )
    if llm_details and llm_details.preferred_time_slot in STANDARD_SLOTS and not is_ambiguous_time:
        slot_id = llm_details.preferred_time_slot

    landmark = (
        llm_details.address_landmark
        if llm_details and llm_details.address_landmark
        else _extract_landmark(msg, state.get("existing_landmark", ""))
    )
    problem = msg if msg else state.get("existing_problem", "")

    missing_fields: List[str] = []
    if not problem:
        missing_fields.append("problem")
    if not landmark:
        missing_fields.append("address_landmark")
    if not slot_id:
        missing_fields.append("preferred_time_slot")

    is_clear = not is_ambiguous_time and len(missing_fields) == 0

    if is_urgent:
        intent = "urgent_safety_handoff"
        handoff_req = True
        urgency = "urgent"
    elif is_ambiguous_time:
        intent = "clarification_needed"
        handoff_req = True
        urgency = "normal"
    elif calling_outcome == "reschedule_requested":
        intent = "reschedule"
        handoff_req = False
        urgency = "normal"
    else:
        intent = "confirm"
        handoff_req = False
        urgency = "normal"

    extracted = ExtractedCustomerDetails(
        appliance=appliance,
        problem=problem,
        address_landmark=landmark,
        preferred_date=service_date,
        preferred_time_slot=slot_id,
        language=language,
        is_clear=is_clear,
        urgency=urgency,
        missing_fields=missing_fields,
        human_handoff_required=handoff_req,
        intent=intent,
    )

    trace = list(state.get("execution_trace") or [])
    trace.append(
        {
            "agent": "detail_agent",
            "model_adapter": model_label,
            "language": language,
            "urgency": urgency,
            "is_clear": is_clear,
            "preferred_time_slot": slot_id,
            "timestamp": now_iso,
        }
    )

    return {
        "extracted_details": extracted.model_dump(),
        "execution_trace": trace,
    }
