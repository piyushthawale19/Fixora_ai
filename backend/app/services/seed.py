from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import (
    AppSetting,
    BookingEvent,
    CallResponse,
    Customer,
    HumanHandoff,
    KnowledgeDocument,
    Technician,
    TechnicianSchedule,
    TokenBlocklist,
    User,
    Visit,
    WaitingList,
)
from app.db.mongo import mongo_store


def _load_default_kb() -> List[Dict[str, Any]]:
    root_kb = Path(__file__).resolve().parents[3] / "data" / "knowledge_base.json"
    if root_kb.exists():
        return json.loads(root_kb.read_text(encoding="utf-8"))
    return [
        {
            "title": "Business Operating Hours",
            "category": "faq",
            "content": "Fixora operates from 9:00 AM to 6:00 PM IST.",
            "is_demo_only": True,
        },
        {
            "title": "Demo Price List — Inspection Visit",
            "category": "price_list",
            "content": "Demo-only sample rate: Inspection visit is ₹199.",
            "is_demo_only": True,
        },
    ]


def ensure_admin_user(db: Session) -> User:
    settings = get_settings()
    admin = db.query(User).filter(User.email == settings.DEMO_ADMIN_EMAIL).first()
    if admin is None:
        admin = User(
            email=settings.DEMO_ADMIN_EMAIL,
            full_name=settings.DEMO_ADMIN_NAME,
            password_hash=hash_password(settings.DEMO_ADMIN_PASSWORD),
            role="admin",
            active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
    return admin


def reset_and_seed(db: Session, include_mongo: bool = True) -> Dict[str, Any]:
    """
    Safely wipe and re-seed deterministic demo operational data:
    - 1 Admin user
    - 3 Technicians
    - 10 Tomorrow Visits (zero double-booked slots)
    - 4 Waiting-list customers
    - 10 Knowledge Base documents (FAQ + Demo Price List)
    - Realistic initial call log & MongoDB documents
    """
    settings = get_settings()
    service_date = settings.get_service_date()
    now = datetime.now(timezone.utc)

    # Delete child tables first respecting FK constraints
    db.query(HumanHandoff).delete()
    db.query(CallResponse).delete()
    db.query(BookingEvent).delete()
    db.query(TechnicianSchedule).delete()
    db.query(WaitingList).delete()
    db.query(Visit).delete()
    db.query(Customer).delete()
    db.query(Technician).delete()
    db.query(KnowledgeDocument).delete()
    db.query(AppSetting).delete()
    db.query(TokenBlocklist).delete()
    db.commit()

    admin = ensure_admin_user(db)

    if include_mongo:
        mongo_store.reset_all()

    # Settings
    default_settings = [
        AppSetting(key="business_name", value="Fixora Home Appliance Repair (Demo)"),
        AppSetting(key="operating_hours", value="9:00 AM - 6:00 PM IST"),
        AppSetting(key="default_language", value="English"),
        AppSetting(key="notifications_enabled", value="true"),
    ]
    db.add_all(default_settings)

    # 3 Technicians
    tech_rajesh = Technician(
        name="Rajesh Sharma",
        phone="+91-9810100101",
        service_area="South Delhi",
        supported_appliances=["Washing Machine", "Refrigerator", "Microwave"],
        active=True,
    )
    tech_vikram = Technician(
        name="Vikram Patel",
        phone="+91-9810100102",
        service_area="West Delhi",
        supported_appliances=["AC", "Refrigerator", "Dishwasher"],
        active=True,
    )
    tech_suresh = Technician(
        name="Suresh Nair",
        phone="+91-9810100103",
        service_area="Central Delhi",
        supported_appliances=["AC", "Washing Machine", "Refrigerator"],
        active=True,
    )
    db.add_all([tech_rajesh, tech_vikram, tech_suresh])
    db.flush()

    # 10 Scheduled Visit Customers (English + Hindi)
    visit_customers_data = [
        ("Ananya Verma", "+91-9871100001", "English", "B-42 Greater Kailash Part 1, South Delhi", "South Delhi"),
        ("Ramesh Gupta", "+91-9871100002", "Hindi", "C-19 Saket Block J, South Delhi", "South Delhi"),
        ("Priya Menon", "+91-9871100003", "English", "A-12 Hauz Khas Enclave, South Delhi", "South Delhi"),
        ("Deepak Malhotra", "+91-9871100004", "English", "24 Rajouri Garden Main Road, West Delhi", "West Delhi"),
        ("Sunita Devi", "+91-9871100005", "Hindi", "E-88 Janakpuri District Centre, West Delhi", "West Delhi"),
        ("Karan Arora", "+91-9871100006", "English", "F-14 Punjabi Bagh West, West Delhi", "West Delhi"),
        ("Meera Iyer", "+91-9871100007", "English", "105 Paschim Vihar Block A, West Delhi", "West Delhi"),
        ("Amitabh Joshi", "+91-9871100008", "Hindi", "17 Karol Bagh Ajmal Khan Rd, Central Delhi", "Central Delhi"),
        ("Ritu Chawla", "+91-9871100009", "English", "8 Connaught Place Outer Circle, Central Delhi", "Central Delhi"),
        ("Harish Kumar", "+91-9871100010", "Hindi", "55 Patel Nagar East, Central Delhi", "Central Delhi"),
    ]
    visit_customers: List[Customer] = []
    for name, phone, lang, addr, area in visit_customers_data:
        c = Customer(
            name=name,
            phone=phone,
            language=lang,
            address=addr,
            service_area=area,
            do_not_call=False,
        )
        db.add(c)
        visit_customers.append(c)
    db.flush()

    # 10 Visits mapped across the 3 technicians with NO duplicate slots
    # Rajesh (South Delhi): 3 booked + 16:00-18:00 open
    # Vikram (West Delhi): 3 booked (10-12, 12-14, 14-16) + 16:00-18:00 open (so 12:00-14:00 is FULL for TC-5, 16:00-18:00 is alternative)
    # Suresh (Central Delhi): 4 booked (10-12, 12-14, 14-16, 16-18)
    visits_spec = [
        (visit_customers[0], "Washing Machine", "Drum not draining water after rinse", "Near City Mall", "10:00-12:00", "confirmed", tech_rajesh.id, 1),
        (visit_customers[1], "Refrigerator", "फ्रिज में कूलिंग कम हो रही है", "हनुमान मंदिर के पास", "12:00-14:00", "scheduled", tech_rajesh.id, 0),
        (visit_customers[2], "Microwave", "Turntable not spinning and uneven heating", "Opposite Metro Gate 2", "14:00-16:00", "scheduled", tech_rajesh.id, 0),
        (visit_customers[3], "AC", "Split AC not starting when powered on", "Behind Central Park", "10:00-12:00", "scheduled", tech_vikram.id, 0),
        (visit_customers[4], "Refrigerator", "फ्रीज़र में बर्फ नहीं जम रही है", "गांधी चौक पेट्रोल पंप के सामने", "12:00-14:00", "confirmed", tech_vikram.id, 1),
        (visit_customers[5], "Dishwasher", "Water leak near lower door gasket", "Near Rajouri Metro Pillar 405", "14:00-16:00", "no_answer", tech_vikram.id, 1),
        (visit_customers[6], "AC", "Low airflow and unusual vibration", "Next to SBI Main Branch", "16:00-18:00", "scheduled", tech_suresh.id, 0),
        (visit_customers[7], "Washing Machine", "स्पिन साइकिल में बहुत आवाज़ आ रही है", "गोल मार्केट के पास", "10:00-12:00", "scheduled", tech_suresh.id, 0),
        (visit_customers[8], "AC", "Burning smell reported near indoor unit wiring", "Near Jubilee Market", "12:00-14:00", "human_handoff", tech_suresh.id, 1),
        (visit_customers[9], "Refrigerator", "थर्मोस्टेट काम नहीं कर रहा है", "पटेल नगर मेट्रो के पास", "14:00-16:00", "scheduled", tech_suresh.id, 0),
    ]

    visits: List[Visit] = []
    for idx, (cust, appliance, problem, landmark, slot_id, status, tech_id, attempts) in enumerate(visits_spec):
        v = Visit(
            customer_id=cust.id,
            appliance=appliance,
            problem=problem,
            address_landmark=landmark,
            service_date=service_date,
            slot_id=slot_id,
            status=status,
            assigned_technician_id=tech_id,
            call_attempts=attempts,
            last_call_at=(now - timedelta(minutes=45 - idx * 3)) if attempts > 0 else None,
        )
        db.add(v)
        visits.append(v)
    db.flush()

    for v in visits:
        sched_status = "confirmed" if v.status == "confirmed" else "booked"
        db.add(
            TechnicianSchedule(
                technician_id=v.assigned_technician_id,
                visit_id=v.id,
                service_date=service_date,
                slot_id=v.slot_id,
                status=sched_status,
            )
        )
        db.add(
            BookingEvent(
                visit_id=v.id,
                event_type="seeded_booking",
                previous_status=None,
                new_status=v.status,
                previous_slot_id=None,
                new_slot_id=v.slot_id,
                technician_id=v.assigned_technician_id,
                actor="seed",
                reason="Initial tomorrow repair schedule",
            )
        )

    # 4 Waiting-list customers
    waitlist_customers_data = [
        ("Neha Kapoor", "+91-9871200001", "English", "M-11 GK-2, South Delhi", "South Delhi", "Washing Machine", "16:00-18:00", "high"),
        ("Manoj Tiwari", "+91-9871200002", "Hindi", "21 Rajendra Place, Central Delhi", "Central Delhi", "AC", "16:00-18:00", "high"),
        ("Farhan Ali", "+91-9871200003", "English", "D-9 Vikaspuri, West Delhi", "West Delhi", "Refrigerator", "14:00-16:00", "medium"),
        ("Kavita Joshi", "+91-9871200004", "Hindi", "G-4 Tilak Nagar, West Delhi", "West Delhi", "AC", "10:00-12:00", "normal"),
    ]
    for name, phone, lang, addr, area, appliance, pref_slot, priority in waitlist_customers_data:
        wc = Customer(
            name=name,
            phone=phone,
            language=lang,
            address=addr,
            service_area=area,
            do_not_call=False,
        )
        db.add(wc)
        db.flush()
        db.add(
            WaitingList(
                customer_id=wc.id,
                appliance=appliance,
                service_area=area,
                preferred_date=service_date,
                preferred_slot=pref_slot,
                priority=priority,
                status="waiting",
            )
        )

    # Knowledge Base documents
    for item in _load_default_kb():
        db.add(
            KnowledgeDocument(
                title=item["title"],
                category=item["category"],
                content=item["content"],
                is_demo_only=item.get("is_demo_only", True),
            )
        )

    # Initial seeded call logs & 1 urgent safety handoff matching Visit #9
    seeded_calls = [
        (
            visits[0],
            "confirm",
            "1",
            "Yes, 10 to 12 works. Washing machine is not draining water, near City Mall.",
            "completed",
            "retain_appointment",
            "Customer confirmed slot via DTMF 1 and provided complete appliance and landmark details.",
            False,
        ),
        (
            visits[4],
            "confirm",
            "1",
            "जी हाँ, कल 12 से 2 बजे का समय ठीक है। गांधी चौक पेट्रोल पंप के सामने।",
            "completed",
            "retain_appointment",
            "Customer confirmed Hindi appointment and landmark details.",
            False,
        ),
        (
            visits[5],
            "no_answer",
            None,
            None,
            "no_answer",
            "hold_for_retry",
            "Customer did not answer outbound confirmation call; original slot preserved.",
            False,
        ),
        (
            visits[8],
            "human_handoff",
            "1",
            "There is a burning smell coming from the indoor AC unit wiring!",
            "escalated",
            "human_handoff",
            "Customer reported a burning smell, which requires urgent human safety review.",
            True,
        ),
    ]

    for v, rtype, key, text, cstatus, decision, reason, handoff in seeded_calls:
        transcript_id = None
        seed_thread_id = f"seed-visit-{v.id}"
        if include_mongo:
            t_res = mongo_store.call_transcripts.insert_one(
                {
                    "visit_id": v.id,
                    "customer_id": v.customer_id,
                    "thread_id": seed_thread_id,
                    "language": v.customer.language,
                    "messages": [
                        {
                            "role": "agent",
                            "text": "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.",
                        },
                        {
                            "role": "customer",
                            "keypad": key,
                            "text": text or "[No Answer]",
                        },
                    ],
                    "created_at": now,
                }
            )
            transcript_id = str(t_res.inserted_id)

            mongo_store.agent_decision_logs.insert_one(
                {
                    "visit_id": v.id,
                    "customer_id": v.customer_id,
                    "thread_id": seed_thread_id,
                    "agent_chain": ["calling_agent", "detail_agent", "decision_agent"],
                    "decision": decision,
                    "reason": reason,
                    "priority": "urgent" if handoff else "normal",
                    "human_handoff_required": handoff,
                    "handoff": {
                        "required": handoff,
                        "safety_alert": handoff,
                        "status": "open" if handoff else "none",
                    },
                    "created_at": now,
                }
            )

        db.add(
            CallResponse(
                visit_id=v.id,
                customer_id=v.customer_id,
                response_type=rtype,
                keypad_input=key,
                response_text=text,
                call_status=cstatus,
                agent_decision=decision,
                decision_reason=reason,
                handoff_required=handoff,
                mongo_transcript_id=transcript_id,
            )
        )

    # Seed the open urgent handoff for Visit #9
    urgent_visit = visits[8]
    db.add(
        HumanHandoff(
            visit_id=urgent_visit.id,
            customer_id=urgent_visit.customer_id,
            thread_id=f"seed-visit-{urgent_visit.id}",
            priority="urgent",
            reason="Customer reported a burning smell near indoor AC wiring — immediate safety review required.",
            safety_alert=True,
            status="open",
        )
    )

    db.commit()

    return {
        "admin_email": admin.email,
        "service_date": service_date.isoformat(),
        "technicians": 3,
        "visits": len(visits),
        "waiting_list": 4,
        "knowledge_documents": db.query(KnowledgeDocument).count(),
        "mongo_mode": mongo_store.mode if include_mongo else "skipped",
    }
