from datetime import datetime, timezone
from typing import Any, Dict, List

from langsmith import traceable

from app.agents.state import FixoraAgentState

INITIAL_IVR_PROMPT = "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."

_DNC_PHRASES = (
    "do not call",
    "don't call",
    "dont call",
    "stop calling",
    "never call",
    "remove my number",
    "कॉल मत",
    "फोन मत",
    "दोबारा कॉल",
)

_OVERRIDE_NOT_HOME_PHRASES = (
    "will not be home",
    "won't be home",
    "not be at home",
    "not at home",
    "out of station",
    "away tomorrow",
    "घर पर नहीं",
    "नहीं रहूंगा",
    "नहीं रहूंगी",
)

_RESCHEDULE_PHRASES = (
    "reschedule",
    "change slot",
    "change the time",
    "another time",
    "move my visit",
    "रीशेड्यूल",
    "समय बदल",
)

_CANCEL_PHRASES = (
    "cancel my visit",
    "cancel the visit",
    "cancel appointment",
    "cancel it",
    "रद्द कर",
)


@traceable(name="calling_agent_node", tags=["calling-agent"])
def run_calling_agent(state: FixoraAgentState) -> Dict[str, Any]:
    """
    Agent 1: Calling Agent.
    Simulates outbound confirmation IVR and enforces:
    - Do-not-call suppression
    - No-answer preservation
    - Invalid DTMF rejection (wrong_key)
    - Override rule: later statement ("not home") overrides an earlier DTMF 1 confirmation
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    trace = list(state.get("execution_trace") or [])
    transcript: List[Dict[str, Any]] = [
        {"role": "agent", "text": INITIAL_IVR_PROMPT, "timestamp": now_iso}
    ]

    if state.get("do_not_call"):
        reply = "Outbound call suppressed because customer has opted out (Do Not Call)."
        transcript.append({"role": "system", "text": reply, "timestamp": now_iso})
        trace.append({"agent": "calling_agent", "outcome": "blocked_dnc", "timestamp": now_iso})
        return {
            "calling_outcome": "blocked_dnc",
            "agent_reply": reply,
            "transcript_messages": transcript,
            "execution_trace": trace,
        }

    msg = (state.get("customer_message") or "").strip()
    msg_lower = msg.lower()
    keypad = (state.get("keypad_input") or "").strip() or None

    if state.get("no_answer"):
        transcript.append({"role": "customer", "keypad": None, "text": "[No Answer]", "timestamp": now_iso})
        reply = "Customer did not answer. Original booking preserved for follow-up."
        transcript.append({"role": "agent", "text": reply, "timestamp": now_iso})
        trace.append({"agent": "calling_agent", "outcome": "no_answer", "timestamp": now_iso})
        return {
            "calling_outcome": "no_answer",
            "agent_reply": reply,
            "transcript_messages": transcript,
            "execution_trace": trace,
        }

    if keypad or msg:
        transcript.append(
            {
                "role": "customer",
                "keypad": keypad,
                "text": msg or f"[Pressed DTMF {keypad}]",
                "timestamp": now_iso,
            }
        )

    # Do-not-call request always wins immediately
    if any(p in msg_lower for p in _DNC_PHRASES):
        reply = (
            "We understand and respect your request. We have marked your number as Do Not Call "
            "and will not place any further automated calls. Thank you."
        )
        transcript.append({"role": "agent", "text": reply, "timestamp": now_iso})
        trace.append({"agent": "calling_agent", "outcome": "do_not_call", "timestamp": now_iso})
        return {
            "calling_outcome": "do_not_call",
            "agent_reply": reply,
            "transcript_messages": transcript,
            "execution_trace": trace,
        }

    # Invalid DTMF key (Test Case 1)
    if keypad is not None and keypad not in {"1", "2", "3"}:
        reply = (
            f"Sorry, '{keypad}' is not a valid option. "
            "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."
        )
        transcript.append({"role": "agent", "text": reply, "timestamp": now_iso})
        trace.append({"agent": "calling_agent", "outcome": "wrong_key", "keypad": keypad, "timestamp": now_iso})
        return {
            "calling_outcome": "wrong_key",
            "agent_reply": reply,
            "transcript_messages": transcript,
            "execution_trace": trace,
        }

    # Test Case 3: Customer pressed 1, then said they will not be home -> override earlier confirmation
    if keypad == "1" and any(p in msg_lower for p in _OVERRIDE_NOT_HOME_PHRASES):
        reply = (
            "Thank you for letting us know you will not be home. I am overriding the earlier "
            "confirmation and switching this to a reschedule request. Which time slot works best for you?"
        )
        transcript.append({"role": "agent", "text": reply, "timestamp": now_iso})
        trace.append(
            {
                "agent": "calling_agent",
                "outcome": "reschedule_requested",
                "note": "Overrode DTMF 1 confirmation based on subsequent customer statement.",
                "timestamp": now_iso,
            }
        )
        return {
            "calling_outcome": "reschedule_requested",
            "agent_reply": reply,
            "transcript_messages": transcript,
            "execution_trace": trace,
        }

    if keypad == "2" or (keypad is None and any(p in msg_lower for p in _CANCEL_PHRASES)):
        reply = "Your cancellation request has been noted. We will release your appointment slot."
        transcript.append({"role": "agent", "text": reply, "timestamp": now_iso})
        trace.append({"agent": "calling_agent", "outcome": "cancelled", "timestamp": now_iso})
        return {
            "calling_outcome": "cancelled",
            "agent_reply": reply,
            "transcript_messages": transcript,
            "execution_trace": trace,
        }

    if (
        keypad == "3"
        or any(p in msg_lower for p in _OVERRIDE_NOT_HOME_PHRASES)
        or any(p in msg_lower for p in _RESCHEDULE_PHRASES)
    ):
        reply = (
            "Sure, let's reschedule your visit. Please share your appliance problem, "
            "nearest landmark, and your preferred 2-hour time slot."
        )
        transcript.append({"role": "agent", "text": reply, "timestamp": now_iso})
        trace.append({"agent": "calling_agent", "outcome": "reschedule_requested", "timestamp": now_iso})
        return {
            "calling_outcome": "reschedule_requested",
            "agent_reply": reply,
            "transcript_messages": transcript,
            "execution_trace": trace,
        }

    # DTMF 1 or active text reply
    reply = (
        "Thank you. To complete your visit details, please share the appliance problem, "
        "your nearest landmark, and confirm your preferred time slot."
    )
    transcript.append({"role": "agent", "text": reply, "timestamp": now_iso})
    trace.append({"agent": "calling_agent", "outcome": "confirmed_dtmf", "timestamp": now_iso})
    return {
        "calling_outcome": "confirmed_dtmf",
        "agent_reply": reply,
        "transcript_messages": transcript,
        "execution_trace": trace,
    }

