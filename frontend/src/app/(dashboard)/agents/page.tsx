"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Play,
  ShieldAlert,
} from "lucide-react";

import { useToast } from "@/components/providers/AppProviders";
import {
  Button,
  Card,
  EmptyState,
  Modal,
  Select,
  Skeleton,
  StatusBadge,
  Textarea,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { HumanHandoff, TestCaseResult } from "@/lib/types";

interface AgentOverviewResponse {
  agents: Array<{
    id: string;
    name: string;
    role: string;
    status: string;
    executions: number;
    escalations: number;
    model_adapter: string;
  }>;
  open_handoffs: number;
  mongo_mode: string;
  langsmith: {
    enabled: boolean;
    project: string;
    endpoint: string;
    note: string;
  };
  recent_executions: Array<Record<string, unknown>>;
  workflow_nodes: string[];
}

export default function AgentsMonitoringPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const [resolveTarget, setResolveTarget] = useState<HumanHandoff | null>(null);
  const [resolutionNotes, setResolutionNotes] = useState("");
  const [approvedStatus, setApprovedStatus] = useState("confirmed");
  const [approvedSlot, setApprovedSlot] = useState("");
  const [testRunResults, setTestRunResults] = useState<TestCaseResult[] | null>(null);

  const { data: overview, isLoading } = useQuery<AgentOverviewResponse>({
    queryKey: ["agents-overview"],
    queryFn: () => apiFetch<AgentOverviewResponse>("/agents/overview"),
  });

  const { data: handoffs } = useQuery<HumanHandoff[]>({
    queryKey: ["handoffs"],
    queryFn: () => apiFetch<HumanHandoff[]>("/handoffs"),
  });

  const resolveMutation = useMutation({
    mutationFn: (payload: {
      handoff_id: number;
      resolution_notes: string;
      new_visit_status: string;
      new_slot_id?: string;
    }) =>
      apiFetch(`/handoffs/${payload.handoff_id}/resolve`, {
        method: "POST",
        body: JSON.stringify({
          resolution_notes: payload.resolution_notes,
          new_visit_status: payload.new_visit_status,
          new_slot_id: payload.new_slot_id || undefined,
        }),
      }),
    onSuccess: () => {
      toast("Human handoff resolved and LangGraph thread resumed.", "success");
      setResolveTarget(null);
      setResolutionNotes("");
      queryClient.invalidateQueries();
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  const runTestsMutation = useMutation({
    mutationFn: () =>
      apiFetch<{ total: number; passed: number; failed: number; results: TestCaseResult[] }>(
        "/test-cases/run",
        { method: "POST" }
      ),
    onSuccess: (res) => {
      setTestRunResults(res.results);
      toast(
        `Executed ${res.total} assignment test cases: ${res.passed} passed, ${res.failed} failed.`,
        res.failed === 0 ? "success" : "error"
      );
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  if (isLoading || !overview) {
    return <Skeleton className="h-96" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#172B4D]">
            AI Agent Monitoring &amp; LangGraph Orchestration
          </h1>
          <p className="text-sm text-[#64748B]">
            Inspect the three connected LangGraph agents, LangSmith tracing state, human handoffs, and the 8 assignment test cases.
          </p>
        </div>
        <Button
          onClick={() => runTestsMutation.mutate()}
          disabled={runTestsMutation.isPending}
        >
          <Play className="w-4 h-4" />
          {runTestsMutation.isPending ? "Running 8 Cases..." : "Run 8 Assignment Test Cases"}
        </Button>
      </div>

      {/* 3 Agents */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {overview.agents.map((ag) => (
          <Card key={ag.id} className="p-5 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Activity className="w-4 h-4 text-[#2563EB]" />
                <h2 className="text-base font-semibold text-[#172B4D]">
                  {ag.name}
                </h2>
              </div>
              <StatusBadge status={ag.status} />
            </div>
            <p className="text-xs text-[#475569]">{ag.role}</p>
            <div className="pt-3 border-t border-[#E2E8F0] grid grid-cols-2 gap-2 text-xs">
              <div>
                <span className="text-[#64748B]">Executions</span>
                <p className="text-lg font-bold text-[#172B4D]">{ag.executions}</p>
              </div>
              <div>
                <span className="text-[#64748B]">Escalations</span>
                <p className="text-lg font-bold text-[#B45309]">{ag.escalations}</p>
              </div>
            </div>
            <p className="text-[11px] text-[#64748B]">
              Adapter: <span className="text-[#172B4D] font-medium">{ag.model_adapter}</span>
            </p>
          </Card>
        ))}
      </div>

      {/* LangGraph Flow & LangSmith Status */}
      <Card className="p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-[#172B4D]">
            Connected LangGraph StateGraph Pipeline
          </h2>
          <span className="text-xs px-2.5 py-1 rounded-full border border-[#E2E8F0] bg-[#F7F9FC] text-[#172B4D]">
            LangSmith: {overview.langsmith.enabled ? `Active (${overview.langsmith.project})` : "Local Audit Mode"} · MongoDB: {overview.mongo_mode}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2 py-2">
          {overview.workflow_nodes.map((node, idx) => (
            <React.Fragment key={node}>
              <div className="px-3 py-1.5 rounded-md text-xs font-semibold bg-[#EFF6FF] text-[#172B4D] border border-[#BFDBFE]">
                {node}
              </div>
              {idx < overview.workflow_nodes.length - 1 && (
                <ArrowRight className="w-3.5 h-3.5 text-[#64748B] shrink-0" />
              )}
            </React.Fragment>
          ))}
        </div>
        <p className="text-xs text-[#64748B]">{overview.langsmith.note}</p>
      </Card>

      {/* 8 Required Test Cases Live Verification */}
      {testRunResults && (
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-[#172B4D]">
              8 Assignment Test Cases Verification Results
            </h2>
            <StatusBadge
              status={
                testRunResults.every((r) => r.status === "PASS") ? "PASS" : "FAIL"
              }
            />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#E2E8F0] text-[#64748B]">
                  <th className="py-2 pr-3 font-semibold">Case</th>
                  <th className="py-2 pr-3 font-semibold">Expected</th>
                  <th className="py-2 pr-3 font-semibold">Actual Result</th>
                  <th className="py-2 pr-3 font-semibold">Decision Reason</th>
                  <th className="py-2 font-semibold">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {testRunResults.map((tc) => (
                  <tr key={tc.id}>
                    <td className="py-2.5 pr-3 font-semibold text-[#172B4D]">
                      {tc.id}: {tc.title}
                    </td>
                    <td className="py-2.5 pr-3 text-[#475569]">{tc.expected}</td>
                    <td className="py-2.5 pr-3 font-mono text-[11px] text-[#172B4D]">
                      {tc.actual}
                    </td>
                    <td className="py-2.5 pr-3 text-[#475569]">{tc.decision_reason}</td>
                    <td className="py-2.5">
                      <StatusBadge status={tc.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Human Handoff Queue */}
      <Card className="p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-[#B91C1C]" />
            <h2 className="text-base font-semibold text-[#172B4D]">
              Human Handoff Queue (LangGraph Interrupt / Resume)
            </h2>
          </div>
          <span className="text-xs text-[#64748B]">
            {overview.open_handoffs} open case(s)
          </span>
        </div>

        {!handoffs || handoffs.length === 0 ? (
          <EmptyState
            icon={<CheckCircle2 className="w-8 h-8 text-[#0F766E]" />}
            title="No human handoffs"
            description="Urgent safety alerts, ambiguous times, or unanswered RAG cost questions appear here."
          />
        ) : (
          <div className="space-y-3">
            {handoffs.map((h) => (
              <div
                key={h.id}
                className={`p-4 rounded-md border flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${h.safety_alert && h.status !== "resolved"
                    ? "border-[#FECACA] bg-[#FEF2F2]/50"
                    : "border-[#E2E8F0] bg-white"
                  }`}
              >
                <div className="space-y-1 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={h.priority} />
                    <StatusBadge status={h.status} />
                    {h.safety_alert && (
                      <span className="inline-flex items-center gap-1 text-[#B91C1C] font-semibold">
                        <AlertTriangle className="w-3.5 h-3.5" /> Safety Alert
                      </span>
                    )}
                    <span className="font-semibold text-[#172B4D]">
                      {h.customer_name} · {h.appliance} (Visit #{h.visit_id})
                    </span>
                  </div>
                  <p className="text-[#475569]">{h.reason}</p>
                  {h.resolution_notes && (
                    <p className="text-[#0F766E]">
                      Resolution ({h.resolved_by}): {h.resolution_notes}
                    </p>
                  )}
                </div>

                {h.status !== "resolved" && (
                  <Button
                    size="sm"
                    onClick={() => {
                      setResolveTarget(h);
                      setResolutionNotes("");
                      setApprovedStatus("confirmed");
                      setApprovedSlot("");
                    }}
                  >
                    Resolve &amp; Resume
                  </Button>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Recent MongoDB Executions */}
      <Card className="p-5 space-y-3">
        <h2 className="text-base font-semibold text-[#172B4D]">
          Recent Agent Execution Logs (MongoDB)
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-[#E2E8F0] text-[#64748B]">
                <th className="py-2 pr-3 font-semibold">Visit</th>
                <th className="py-2 pr-3 font-semibold">Agent Chain</th>
                <th className="py-2 pr-3 font-semibold">Decision</th>
                <th className="py-2 pr-3 font-semibold">Handoff</th>
                <th className="py-2 font-semibold">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E2E8F0]">
              {overview.recent_executions.map((log, idx) => (
                <tr key={idx}>
                  <td className="py-2.5 pr-3 font-semibold text-[#172B4D]">
                    #{String(log.visit_id ?? "-")}
                  </td>
                  <td className="py-2.5 pr-3 text-[#475569]">
                    {Array.isArray(log.agent_chain)
                      ? log.agent_chain.join(" → ")
                      : "-"}
                  </td>
                  <td className="py-2.5 pr-3">
                    <StatusBadge status={String(log.decision || "unknown")} />
                  </td>
                  <td className="py-2.5 pr-3">
                    {log.human_handoff_required ? "Yes" : "No"}
                  </td>
                  <td className="py-2.5 text-[#475569]">
                    {String(log.reason || "-")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Modal
        open={Boolean(resolveTarget)}
        onClose={() => setResolveTarget(null)}
        title={`Resolve Handoff #${resolveTarget?.id} (Visit #${resolveTarget?.visit_id})`}
        maxWidth="max-w-md"
      >
        {resolveTarget && (
          <div className="space-y-4">
            <p className="text-xs text-[#475569]">{resolveTarget.reason}</p>
            <div>
              <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                Target Visit Status
              </label>
              <Select
                value={approvedStatus}
                onChange={(e) => setApprovedStatus(e.target.value)}
              >
                <option value="confirmed">Confirmed</option>
                <option value="rescheduled">Rescheduled (assign slot)</option>
                <option value="cancelled">Cancelled (release slot)</option>
              </Select>
            </div>
            {approvedStatus === "rescheduled" && (
              <div>
                <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                  Approved Slot
                </label>
                <Select
                  value={approvedSlot}
                  onChange={(e) => setApprovedSlot(e.target.value)}
                >
                  <option value="">Select slot...</option>
                  <option value="10:00-12:00">10:00-12:00</option>
                  <option value="12:00-14:00">12:00-14:00</option>
                  <option value="14:00-16:00">14:00-16:00</option>
                  <option value="16:00-18:00">16:00-18:00</option>
                </Select>
              </div>
            )}
            <div>
              <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                Coordinator Resolution Notes
              </label>
              <Textarea
                rows={3}
                placeholder="e.g. Spoke with customer, advised safety inspection and confirmed slot."
                value={resolutionNotes}
                onChange={(e) => setResolutionNotes(e.target.value)}
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setResolveTarget(null)}>
                Cancel
              </Button>
              <Button
                disabled={resolutionNotes.trim().length < 3 || resolveMutation.isPending}
                onClick={() =>
                  resolveMutation.mutate({
                    handoff_id: resolveTarget.id,
                    resolution_notes: resolutionNotes,
                    new_visit_status: approvedStatus,
                    new_slot_id: approvedSlot || undefined,
                  })
                }
              >
                {resolveMutation.isPending ? "Resuming..." : "Resolve & Resume"}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

