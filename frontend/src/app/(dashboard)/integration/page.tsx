"use client";

import React from "react";

import { IntegrationDiagram } from "@/components/diagrams/IntegrationDiagram";
import { Card } from "@/components/ui/primitives";

const API_ROWS = [
  { name: "Booking Retrieval API", endpoint: "GET /api/v1/visits", purpose: "Pull tomorrow's booked visits from existing booking platform / PostgreSQL." },
  { name: "Customer Details API", endpoint: "POST /api/v1/visits/{id}/details", purpose: "Submit English/Hindi voice or text transcripts for Pydantic JSON extraction." },
  { name: "Visit Update API", endpoint: "PATCH /api/v1/visits/{id}", purpose: "Update problem, landmark, slot, or cancellation state transactionally." },
  { name: "Schedule Availability API", endpoint: "GET /api/v1/schedule", purpose: "Query real-time technician slot capacity and enforce no double-booking." },
  { name: "Call Campaign API", endpoint: "POST /api/v1/campaigns/start", purpose: "Launch outbound confirmation calls while respecting do_not_call flags." },
  { name: "Human Handoff API", endpoint: "GET / POST /api/v1/handoffs/{id}/resolve", purpose: "Escalate urgent/unclear cases and resume paused LangGraph threads." },
];

const WEBHOOK_ROWS = [
  { event: "call.initiated", payload: "call_sid, visit_id, attempt_no", handling: "Increment call_attempts and log outbound timestamp." },
  { event: "call.answered", payload: "call_sid, answered_at", handling: "Deliver IVR prompt: Press 1 confirm, 2 cancel, 3 reschedule." },
  { event: "call.dtmf_received", payload: "call_sid, digits, speech_text", handling: "Route into LangGraph Calling Agent; apply override rules if text contradicts DTMF." },
  { event: "call.completed", payload: "call_sid, duration, recording_url", handling: "Persist transcript to MongoDB and decision to PostgreSQL." },
  { event: "call.failed / no_answer", payload: "call_sid, sip_code, reason", handling: "Preserve booking slot and mark no_answer for retry." },
  { event: "customer.opt_out", payload: "customer_phone, keyword", handling: "Set customers.do_not_call = true immediately and suppress future campaigns." },
];

const FAILURE_ROWS = [
  { scenario: "Telephony provider unavailable", strategy: "Exponential backoff retry (3 attempts) on 5xx/network errors; queue visit for manual admin follow-up." },
  { scenario: "Customer does not answer", strategy: "Non-destructive status update (no_answer); never auto-release slot or allocate waitlist." },
  { scenario: "Duplicate webhook event", strategy: "Require X-Idempotency-Key / provider EventSid deduplication so retries never double-process DTMF." },
  { scenario: "AI model unavailable", strategy: "Graceful fallback to deterministic IVR + rule-based slot/safety checks; escalate free-text ambiguity to human." },
  { scenario: "RAG retrieval failure", strategy: "Never fabricate prices or policies; return structured no-answer and route to human coordinator." },
  { scenario: "Database timeout", strategy: "Connection pool pre-ping + atomic transaction rollback; surface clean 503 without partial state." },
  { scenario: "Schedule conflict", strategy: "PostgreSQL UNIQUE(technician_id, service_date, slot_id) rejects race conditions with HTTP 409 and suggests open alternatives." },
  { scenario: "Human handoff service unavailable", strategy: "Persist handoff row locally in PostgreSQL human_handoffs + LangGraph MemorySaver thread before alerting." },
];

export default function IntegrationDesignPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-[#172B4D]">
          Integration Architecture &amp; Production Design
        </h1>
        <p className="text-sm text-[#64748B]">
          How Fixora connects an existing appliance booking platform with FastAPI, LangGraph, RAG, PostgreSQL, MongoDB, telephony webhooks, and LangSmith.
        </p>
      </div>

      {/* Visual Architecture Diagram */}
      <Card className="p-5 space-y-3">
        <h2 className="text-base font-semibold text-[#172B4D]">
          End-to-End System Architecture
        </h2>
        <IntegrationDiagram />
        <p className="text-xs text-[#64748B]">
          Deterministic scheduling constraints and relational records live in PostgreSQL; unstructured call transcripts, extracted bilingual JSON, and agent reasoning trails live in MongoDB.
        </p>
      </Card>

      {/* APIs & Webhooks */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5 space-y-3">
          <h2 className="text-base font-semibold text-[#172B4D]">
            Platform REST APIs
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#E2E8F0] text-[#64748B]">
                  <th className="py-2 pr-3 font-semibold">API</th>
                  <th className="py-2 pr-3 font-semibold">Route</th>
                  <th className="py-2 font-semibold">Responsibility</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {API_ROWS.map((row) => (
                  <tr key={row.name}>
                    <td className="py-2.5 pr-3 font-semibold text-[#172B4D]">
                      {row.name}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-[11px] text-[#2563EB]">
                      {row.endpoint}
                    </td>
                    <td className="py-2.5 text-[#475569]">{row.purpose}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-base font-semibold text-[#172B4D]">
            Telephony Provider Webhooks (Twilio / Exotel)
          </h2>
          <p className="text-xs text-[#64748B]">
            In production, every webhook verifies an HMAC-SHA256{" "}
            <code className="text-[#172B4D]">X-Twilio-Signature</code> / provider
            signature header and deduplicates on{" "}
            <code className="text-[#172B4D]">EventSid</code> before mutating state.
          </p>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#E2E8F0] text-[#64748B]">
                  <th className="py-2 pr-3 font-semibold">Event</th>
                  <th className="py-2 pr-3 font-semibold">Key Fields</th>
                  <th className="py-2 font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {WEBHOOK_ROWS.map((row) => (
                  <tr key={row.event}>
                    <td className="py-2.5 pr-3 font-mono font-semibold text-[#172B4D]">
                      {row.event}
                    </td>
                    <td className="py-2.5 pr-3 text-[#64748B]">{row.payload}</td>
                    <td className="py-2.5 text-[#475569]">{row.handling}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      {/* Database Mapping */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card className="p-5 space-y-2">
          <h2 className="text-base font-semibold text-[#0F766E]">
            PostgreSQL — Structured Operational Data
          </h2>
          <ul className="text-xs text-[#475569] space-y-1.5 list-disc list-inside">
            <li><strong>users &amp; token_blocklist:</strong> bcrypt-hashed admin accounts and revoked JWT IDs.</li>
            <li><strong>customers:</strong> contact profile, preferred language, service_area, and <code>do_not_call</code> opt-out flag.</li>
            <li><strong>technicians &amp; technician_schedule:</strong> skills, area coverage, and <code>UNIQUE(technician_id, service_date, slot_id)</code> slot lock.</li>
            <li><strong>visits, waiting_list, call_responses, booking_events, human_handoffs:</strong> ACID-transactional booking lifecycle.</li>
          </ul>
        </Card>

        <Card className="p-5 space-y-2">
          <h2 className="text-base font-semibold text-[#172B4D]">
            MongoDB — Unstructured AI &amp; Conversation Data
          </h2>
          <ul className="text-xs text-[#475569] space-y-1.5 list-disc list-inside">
            <li><strong>call_transcripts:</strong> multi-turn English/Hindi agent and customer conversation arrays.</li>
            <li><strong>extracted_customer_details:</strong> original utterance paired with flexible Pydantic-validated JSON payloads.</li>
            <li><strong>agent_decision_logs:</strong> LangGraph node chain, RAG retrieved chunks, confidence scores, and nested <code>human_handoff_required</code> flags.</li>
          </ul>
        </Card>
      </div>

      {/* Failure Handling */}
      <Card className="p-5 space-y-3">
        <h2 className="text-base font-semibold text-[#172B4D]">
          Failure Handling &amp; Resilience Matrix
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-[#E2E8F0] text-[#64748B]">
                <th className="py-2 pr-4 font-semibold">Failure Scenario</th>
                <th className="py-2 font-semibold">Production Handling Strategy</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E2E8F0]">
              {FAILURE_ROWS.map((row) => (
                <tr key={row.scenario}>
                  <td className="py-2.5 pr-4 font-semibold text-[#172B4D] whitespace-nowrap">
                    {row.scenario}
                  </td>
                  <td className="py-2.5 text-[#475569]">{row.strategy}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

