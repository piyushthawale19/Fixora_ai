import React from "react";

export function IntegrationDiagram() {
  return (
    <div className="w-full overflow-x-auto">
      <svg
        viewBox="0 0 1060 460"
        className="w-full min-w-[820px] h-auto"
        role="img"
        aria-label="Fixora End-to-End Integration Architecture Diagram"
      >
        <defs>
          <marker
            id="arrow"
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerWidth="7"
            markerHeight="7"
            orient="auto-start-reverse"
          >
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#475569" />
          </marker>
          <marker
            id="arrow-blue"
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerWidth="7"
            markerHeight="7"
            orient="auto-start-reverse"
          >
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#2563EB" />
          </marker>
          <marker
            id="arrow-red"
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerWidth="7"
            markerHeight="7"
            orient="auto-start-reverse"
          >
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#B91C1C" />
          </marker>
        </defs>

        {/* Background Grid Surface */}
        <rect x="0" y="0" width="1060" height="460" rx="10" fill="#F7F9FC" stroke="#E2E8F0" />

        {/* 1. Existing Booking Platform */}
        <rect x="24" y="40" width="200" height="84" rx="8" fill="#FFFFFF" stroke="#CBD5E1" strokeWidth="1.5" />
        <text x="124" y="68" textAnchor="middle" fontSize="13" fontWeight="700" fill="#172B4D">Existing Booking Platform</text>
        <text x="124" y="88" textAnchor="middle" fontSize="11" fill="#475569">CRM / Order Sync APIs</text>
        <text x="124" y="106" textAnchor="middle" fontSize="10" fill="#64748B">Visits · Customers · Techs</text>

        {/* 2. Next.js Admin Frontend */}
        <rect x="24" y="178" width="200" height="92" rx="8" fill="#EFF6FF" stroke="#2563EB" strokeWidth="1.5" />
        <text x="124" y="206" textAnchor="middle" fontSize="13" fontWeight="700" fill="#172B4D">Fixora Frontend (Next.js)</text>
        <text x="124" y="226" textAnchor="middle" fontSize="11" fill="#2563EB">Dashboard · Call Simulator</text>
        <text x="124" y="244" textAnchor="middle" fontSize="10" fill="#475569">Schedule · Waitlist · Handoffs</text>
        <text x="124" y="259" textAnchor="middle" fontSize="10" fill="#64748B">HttpOnly JWT Cookie Auth</text>

        {/* 3. Telephony Provider / Webhook */}
        <rect x="24" y="324" width="200" height="92" rx="8" fill="#FFFFFF" stroke="#CBD5E1" strokeWidth="1.5" />
        <text x="124" y="352" textAnchor="middle" fontSize="13" fontWeight="700" fill="#172B4D">Telephony / Simulator</text>
        <text x="124" y="372" textAnchor="middle" fontSize="11" fill="#475569">Twilio / Exotel Webhooks</text>
        <text x="124" y="390" textAnchor="middle" fontSize="10" fill="#64748B">HMAC Sig + Idempotency Key</text>
        <text x="124" y="405" textAnchor="middle" fontSize="10" fill="#64748B">DTMF · ASR · Opt-Out Events</text>

        {/* 4. FastAPI Backend */}
        <rect x="290" y="152" width="220" height="144" rx="8" fill="#FFFFFF" stroke="#2563EB" strokeWidth="2" />
        <text x="400" y="180" textAnchor="middle" fontSize="14" fontWeight="700" fill="#172B4D">FastAPI Backend APIs</text>
        <text x="400" y="202" textAnchor="middle" fontSize="11" fill="#475569">JWT + bcrypt · Rate Limiter</text>
        <text x="400" y="220" textAnchor="middle" fontSize="11" fill="#475569">Booking &amp; Waitlist Engine</text>
        <text x="400" y="238" textAnchor="middle" fontSize="11" fill="#475569">Webhook Verification</text>
        <text x="400" y="256" textAnchor="middle" fontSize="11" fill="#475569">Transactional Slot Locking</text>
        <text x="400" y="276" textAnchor="middle" fontSize="10" fill="#2563EB">/api/v1/* REST Endpoints</text>

        {/* 5. LangGraph Multi-Agent Orchestrator */}
        <rect x="575" y="40" width="235" height="150" rx="8" fill="#EFF6FF" stroke="#2563EB" strokeWidth="1.5" />
        <text x="692" y="66" textAnchor="middle" fontSize="13" fontWeight="700" fill="#172B4D">LangGraph StateGraph</text>
        <rect x="595" y="80" width="195" height="24" rx="4" fill="#FFFFFF" stroke="#BFDBFE" />
        <text x="692" y="96" textAnchor="middle" fontSize="11" fontWeight="600" fill="#172B4D">1. Calling Agent (DTMF / DNC)</text>
        <rect x="595" y="112" width="195" height="24" rx="4" fill="#FFFFFF" stroke="#BFDBFE" />
        <text x="692" y="128" textAnchor="middle" fontSize="11" fontWeight="600" fill="#172B4D">2. Detail Agent (EN/HI JSON)</text>
        <rect x="595" y="144" width="195" height="24" rx="4" fill="#FFFFFF" stroke="#BFDBFE" />
        <text x="692" y="160" textAnchor="middle" fontSize="11" fontWeight="600" fill="#172B4D">3. Decision Agent + HITL</text>

        {/* 6. LangChain RAG */}
        <rect x="575" y="220" width="235" height="86" rx="8" fill="#FFFFFF" stroke="#CBD5E1" strokeWidth="1.5" />
        <text x="692" y="246" textAnchor="middle" fontSize="13" fontWeight="700" fill="#172B4D">LangChain RAG Pipeline</text>
        <text x="692" y="266" textAnchor="middle" fontSize="11" fill="#475569">FAQ &amp; Demo Price Retriever</text>
        <text x="692" y="284" textAnchor="middle" fontSize="10" fill="#B45309">No-Answer -&gt; Human Escalation</text>

        {/* 7. LangSmith Tracing */}
        <rect x="575" y="336" width="235" height="80" rx="8" fill="#FFFFFF" stroke="#CBD5E1" strokeWidth="1.5" />
        <text x="692" y="364" textAnchor="middle" fontSize="13" fontWeight="700" fill="#172B4D">LangSmith Observability</text>
        <text x="692" y="384" textAnchor="middle" fontSize="11" fill="#475569">Graph Traces · Tags · Latency</text>
        <text x="692" y="400" textAnchor="middle" fontSize="10" fill="#64748B">Errors &amp; Escalated Runs</text>

        {/* 8. PostgreSQL */}
        <rect x="865" y="40" width="170" height="105" rx="8" fill="#ECFDF5" stroke="#0F766E" strokeWidth="1.5" />
        <text x="950" y="68" textAnchor="middle" fontSize="13" fontWeight="700" fill="#0F766E">PostgreSQL</text>
        <text x="950" y="88" textAnchor="middle" fontSize="10" fill="#172B4D">visits · customers · techs</text>
        <text x="950" y="104" textAnchor="middle" fontSize="10" fill="#172B4D">technician_schedule</text>
        <text x="950" y="120" textAnchor="middle" fontSize="10" fontWeight="600" fill="#0F766E">UNIQUE (tech, date, slot)</text>
        <text x="950" y="135" textAnchor="middle" fontSize="10" fill="#475569">waiting_list · handoffs</text>

        {/* 9. MongoDB */}
        <rect x="865" y="176" width="170" height="105" rx="8" fill="#FFFFFF" stroke="#CBD5E1" strokeWidth="1.5" />
        <text x="950" y="204" textAnchor="middle" fontSize="13" fontWeight="700" fill="#172B4D">MongoDB</text>
        <text x="950" y="224" textAnchor="middle" fontSize="10" fill="#475569">call_transcripts</text>
        <text x="950" y="241" textAnchor="middle" fontSize="10" fill="#475569">extracted_customer_details</text>
        <text x="950" y="258" textAnchor="middle" fontSize="10" fill="#475569">agent_decision_logs</text>

        {/* 10. Human Support Workflow */}
        <rect x="865" y="316" width="170" height="100" rx="8" fill="#FEF2F2" stroke="#B91C1C" strokeWidth="1.5" />
        <text x="950" y="344" textAnchor="middle" fontSize="13" fontWeight="700" fill="#B91C1C">Human Support Queue</text>
        <text x="950" y="364" textAnchor="middle" fontSize="10" fill="#172B4D">Urgent Safety Alerts</text>
        <text x="950" y="380" textAnchor="middle" fontSize="10" fill="#172B4D">Unclear Slots &amp; Estimates</text>
        <text x="950" y="396" textAnchor="middle" fontSize="10" fontWeight="600" fill="#B91C1C">LangGraph Resume API</text>

        {/* Arrows */}
        <line x1="224" y1="82" x2="290" y2="180" stroke="#475569" strokeWidth="1.5" markerEnd="url(#arrow)" />
        <line x1="224" y1="224" x2="290" y2="224" stroke="#2563EB" strokeWidth="2" markerEnd="url(#arrow-blue)" />
        <line x1="224" y1="366" x2="290" y2="270" stroke="#475569" strokeWidth="1.5" markerEnd="url(#arrow)" />

        <line x1="510" y1="190" x2="575" y2="115" stroke="#2563EB" strokeWidth="2" markerEnd="url(#arrow-blue)" />
        <line x1="510" y1="245" x2="575" y2="262" stroke="#475569" strokeWidth="1.5" markerEnd="url(#arrow)" />
        <line x1="692" y1="190" x2="692" y2="220" stroke="#475569" strokeWidth="1.5" markerEnd="url(#arrow)" />
        <line x1="692" y1="306" x2="692" y2="336" stroke="#475569" strokeWidth="1.5" markerEnd="url(#arrow)" />

        <line x1="810" y1="95" x2="865" y2="95" stroke="#0F766E" strokeWidth="1.5" markerEnd="url(#arrow)" />
        <line x1="810" y1="140" x2="865" y2="225" stroke="#475569" strokeWidth="1.5" markerEnd="url(#arrow)" />
        <line x1="810" y1="168" x2="865" y2="355" stroke="#B91C1C" strokeWidth="1.5" markerEnd="url(#arrow-red)" />
      </svg>
    </div>
  );
}

