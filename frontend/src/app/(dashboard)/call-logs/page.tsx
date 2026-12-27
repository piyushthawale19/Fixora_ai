"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Eye, History, Search } from "lucide-react";

import {
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Select,
  Skeleton,
  StatusBadge,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { CallDetail, CallResponse } from "@/lib/types";

const FILTER_OPTIONS = [
  { value: "", label: "All Call Results" },
  { value: "confirm", label: "Confirmed" },
  { value: "cancel", label: "Cancelled" },
  { value: "reschedule", label: "Rescheduled" },
  { value: "no_answer", label: "No Answer" },
  { value: "wrong_key", label: "Invalid Key" },
  { value: "human_handoff", label: "Human Handoff" },
  { value: "do_not_call", label: "Do Not Call" },
];

export default function CallLogsPage() {
  const [filterType, setFilterType] = useState("");
  const [search, setSearch] = useState("");
  const [selectedCallId, setSelectedCallId] = useState<number | null>(null);

  const { data: calls, isLoading } = useQuery<CallResponse[]>({
    queryKey: ["calls", filterType],
    queryFn: () =>
      apiFetch<CallResponse[]>(
        `/calls${filterType ? `?response_type=${filterType}` : ""}`
      ),
  });

  const { data: detail, isLoading: detailLoading } = useQuery<CallDetail>({
    queryKey: ["call-detail", selectedCallId],
    queryFn: () => apiFetch<CallDetail>(`/calls/${selectedCallId}`),
    enabled: selectedCallId !== null,
  });

  const filtered = (calls || []).filter((c) => {
    const q = search.toLowerCase();
    return (
      !q ||
      c.customer_name.toLowerCase().includes(q) ||
      c.appliance.toLowerCase().includes(q) ||
      (c.response_text || "").toLowerCase().includes(q) ||
      (c.decision_reason || "").toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-[#172B4D]">
          Call History &amp; Transcripts
        </h1>
        <p className="text-sm text-[#64748B]">
          Audit every simulated call response stored in PostgreSQL alongside full transcripts and AI JSON in MongoDB.
        </p>
      </div>

      <Card className="p-4 space-y-4">
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-[#64748B] absolute left-3 top-2.5" />
            <Input
              placeholder="Search customer, appliance, response, or decision..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
          <div className="sm:w-56">
            <Select
              value={filterType}
              onChange={(e) => setFilterType(e.target.value)}
            >
              {FILTER_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </Select>
          </div>
        </div>

        {isLoading ? (
          <Skeleton className="h-64" />
        ) : filtered.length === 0 ? (
          <EmptyState
            icon={<History className="w-8 h-8" />}
            title="No matching call logs"
            description="Adjust your filter or simulate calls from the Call Campaign page."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#E2E8F0] text-[#64748B]">
                  <th className="py-2.5 pr-3 font-semibold">Customer</th>
                  <th className="py-2.5 pr-3 font-semibold">Call Result</th>
                  <th className="py-2.5 pr-3 font-semibold">Timestamp</th>
                  <th className="py-2.5 pr-3 font-semibold">Response / Keypad</th>
                  <th className="py-2.5 pr-3 font-semibold">Transcript</th>
                  <th className="py-2.5 pr-3 font-semibold">Agent Decision</th>
                  <th className="py-2.5 pr-3 font-semibold">Handoff</th>
                  <th className="py-2.5 font-semibold">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {filtered.map((c) => (
                  <tr key={c.id} className="hover:bg-[#F7F9FC]/60">
                    <td className="py-3 pr-3">
                      <div className="font-semibold text-[#172B4D]">
                        {c.customer_name}
                      </div>
                      <div className="text-[11px] text-[#64748B]">
                        {c.appliance} · {c.slot_id}
                      </div>
                    </td>
                    <td className="py-3 pr-3">
                      <StatusBadge status={c.response_type} />
                    </td>
                    <td className="py-3 pr-3 text-[#64748B] whitespace-nowrap">
                      {new Date(c.created_at).toLocaleString()}
                    </td>
                    <td className="py-3 pr-3 text-[#475569] max-w-xs">
                      {c.keypad_input && (
                        <span className="inline-block mr-1.5 px-1.5 py-0.5 rounded bg-[#F1F5F9] font-mono text-[11px] text-[#172B4D]">
                          Key {c.keypad_input}
                        </span>
                      )}
                      <span>{c.response_text || "-"}</span>
                    </td>
                    <td className="py-3 pr-3">
                      {c.mongo_transcript_id ? (
                        <span className="text-[#0F766E] font-medium">Available</span>
                      ) : (
                        <span className="text-[#64748B]">None</span>
                      )}
                    </td>
                    <td className="py-3 pr-3 text-[#475569] max-w-xs">
                      <div className="font-medium text-[#172B4D]">
                        {c.agent_decision || "-"}
                      </div>
                      <div className="text-[11px] text-[#64748B] truncate">
                        {c.decision_reason}
                      </div>
                    </td>
                    <td className="py-3 pr-3">
                      {c.handoff_required ? (
                        <StatusBadge status="human_handoff" label="Required" />
                      ) : (
                        <span className="text-[#64748B]">No</span>
                      )}
                    </td>
                    <td className="py-3">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => setSelectedCallId(c.id)}
                      >
                        <Eye className="w-3.5 h-3.5" />
                        Inspect
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={selectedCallId !== null}
        onClose={() => setSelectedCallId(null)}
        title={`Call Inspection #${selectedCallId}`}
        maxWidth="max-w-3xl"
      >
        {detailLoading || !detail ? (
          <Skeleton className="h-48" />
        ) : (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-3 rounded-md bg-[#F7F9FC] border border-[#E2E8F0]">
              <div>
                <span className="text-[#64748B]">Customer</span>
                <p className="font-semibold text-[#172B4D]">{detail.call.customer_name}</p>
              </div>
              <div>
                <span className="text-[#64748B]">Appliance</span>
                <p className="font-semibold text-[#172B4D]">{detail.call.appliance}</p>
              </div>
              <div>
                <span className="text-[#64748B]">Result</span>
                <div className="mt-0.5"><StatusBadge status={detail.call.response_type} /></div>
              </div>
              <div>
                <span className="text-[#64748B]">Decision</span>
                <p className="font-semibold text-[#172B4D]">{detail.call.agent_decision || "-"}</p>
              </div>
            </div>

            <div>
              <h4 className="font-semibold text-[#172B4D] mb-1.5">
                MongoDB Transcript (call_transcripts)
              </h4>
              <pre className="p-3 rounded-md bg-[#F7F9FC] border border-[#E2E8F0] overflow-x-auto whitespace-pre-wrap">
                {JSON.stringify(detail.transcript, null, 2)}
              </pre>
            </div>

            <div>
              <h4 className="font-semibold text-[#172B4D] mb-1.5">
                Extracted Customer Details (extracted_customer_details)
              </h4>
              <pre className="p-3 rounded-md bg-[#F7F9FC] border border-[#E2E8F0] overflow-x-auto whitespace-pre-wrap">
                {JSON.stringify(detail.extracted_details, null, 2)}
              </pre>
            </div>

            <div>
              <h4 className="font-semibold text-[#172B4D] mb-1.5">
                Agent Decision Log (agent_decision_logs)
              </h4>
              <pre className="p-3 rounded-md bg-[#F7F9FC] border border-[#E2E8F0] overflow-x-auto whitespace-pre-wrap">
                {JSON.stringify(detail.decision_log, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

