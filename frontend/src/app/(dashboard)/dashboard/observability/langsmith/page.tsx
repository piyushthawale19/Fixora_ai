"use client";

import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Copy,
  ExternalLink,
  GitBranch,
  Play,
  RefreshCw,
  Share2,
  ShieldAlert,
  XCircle,
} from "lucide-react";

import { useToast } from "@/components/providers/AppProviders";
import {
  Button,
  Card,
  EmptyState,
  Skeleton,
  StatusBadge,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

interface ObservabilityStatus {
  cloud_status: "Cloud Connected" | "Cloud Disconnected" | string;
  tracing_enabled: boolean;
  api_key_configured: boolean;
  connected: boolean;
  project_name: string;
  endpoint: string;
  reason: string | null;
}

interface TraceRecord {
  id: number;
  test_execution_id: string;
  trace_id: string | null;
  run_id: string;
  project_name: string;
  scenario: string;
  executed_agents: string[];
  execution_status: "success" | "failed" | "handoff" | string;
  trace_mode: "local_simulation" | "cloud_pending" | "cloud_verified" | "sharing_failed" | string;
  cloud_verified: boolean;
  share_url: string | null;
  is_public: boolean;
  created_at: string | null;
  verified_at: string | null;
  error_summary: string | null;
}

interface TracesResponse {
  summary: {
    total: number;
    local_executions: number;
    cloud_traces: number;
    cloud_success: number;
    cloud_failed: number;
    cloud_handoff: number;
    success: number;
    failed: number;
    handoff: number;
    shared: number;
  };
  traces: TraceRecord[];
}

const TRACE_MODE_BADGE: Record<string, { status: string; label: string }> = {
  cloud_verified: { status: "confirmed", label: "Trace Verified" },
  cloud_pending: { status: "waiting", label: "Trace Pending" },
  sharing_failed: { status: "human_handoff", label: "Sharing Failed" },
  local_simulation: { status: "cancelled", label: "Local Simulation" },
};

export default function LangSmithTraceCenterPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const { data: statusData, isLoading: statusLoading } = useQuery<ObservabilityStatus>({
    queryKey: ["observability-status"],
    queryFn: () => apiFetch<ObservabilityStatus>("/observability/status"),
  });

  const { data: tracesData, isLoading: tracesLoading, isError } = useQuery<TracesResponse>({
    queryKey: ["observability-traces"],
    queryFn: () => apiFetch<TracesResponse>("/observability/traces"),
  });

  const runMutation = useMutation({
    mutationFn: (endpoint: string) =>
      apiFetch(endpoint, { method: "POST" }),
    onSuccess: () => {
      toast("Trace test execution completed.", "success");
      queryClient.invalidateQueries({ queryKey: ["observability-traces"] });
      queryClient.invalidateQueries({ queryKey: ["observability-status"] });
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  const refreshMutation = useMutation({
    mutationFn: async () => {
      const rows = tracesData?.traces || [];
      if (rows.length > 0) {
        await Promise.all(
          rows.slice(0, 5).map((r) =>
            apiFetch(`/observability/traces/${r.run_id}?refresh=true`)
          )
        );
      }
      await queryClient.invalidateQueries({ queryKey: ["observability-traces"] });
      await queryClient.invalidateQueries({ queryKey: ["observability-status"] });
    },
    onSuccess: () => toast("Trace status refreshed from backend.", "info"),
    onError: (err: Error) => toast(err.message, "error"),
  });

  const shareMutation = useMutation({
    mutationFn: (runId: string) =>
      apiFetch<TraceRecord>(`/observability/traces/${runId}/share`, {
        method: "POST",
      }),
    onSuccess: (rec) => {
      toast(
        rec.share_url ? "Verified LangSmith share URL generated." : "Share requested.",
        "success"
      );
      queryClient.invalidateQueries({ queryKey: ["observability-traces"] });
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  function copyUrl(url: string | null) {
    if (!url) {
      toast("No verified public LangSmith URL is available for this trace.", "error");
      return;
    }
    navigator.clipboard.writeText(url);
    toast("Verified LangSmith trace URL copied to clipboard.", "success");
  }

  const summary = tracesData?.summary || {
    total: 0,
    local_executions: 0,
    cloud_traces: 0,
    cloud_success: 0,
    cloud_failed: 0,
    cloud_handoff: 0,
    success: 0,
    failed: 0,
    handoff: 0,
    shared: 0,
  };
  const traces = tracesData?.traces || [];
  const anyRunning = runMutation.isPending || refreshMutation.isPending;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#172B4D]">
            LangSmith Trace Center
          </h1>
          <p className="text-sm text-[#64748B]">
            Separates local simulated runs from verified LangSmith cloud traces and public shareable URLs.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => refreshMutation.mutate()}
            disabled={anyRunning}
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh Trace Status
          </Button>
          <Button
            size="sm"
            onClick={() => runMutation.mutate("/observability/run-all-tests")}
            disabled={anyRunning}
          >
            <Play className="w-3.5 h-3.5" />
            {runMutation.isPending ? "Running..." : "Run All Trace Tests"}
          </Button>
        </div>
      </div>

      {/* Cloud Connection Status */}
      {statusLoading ? (
        <Skeleton className="h-16" />
      ) : statusData ? (
        <Card
          className={`p-4 border ${
            statusData.connected
              ? "border-[#A7F3D0] bg-[#ECFDF5]/60"
              : "border-[#FECACA] bg-[#FEF2F2]/60"
          }`}
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
            <div className="flex items-start sm:items-center gap-2.5">
              {statusData.connected ? (
                <CheckCircle2 className="w-4 h-4 text-[#0F766E] shrink-0" />
              ) : (
                <AlertTriangle className="w-4 h-4 text-[#B91C1C] shrink-0" />
              )}
              <div>
                <span className="font-semibold text-[#172B4D]">
                  {statusData.cloud_status}
                </span>
                <span className="text-[#475569] ml-2">
                  Project: <code>{statusData.project_name}</code>
                </span>
                {statusData.reason && (
                  <p className="text-[#B91C1C] mt-0.5">{statusData.reason}</p>
                )}
              </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <StatusBadge
                status={statusData.connected ? "confirmed" : "human_handoff"}
                label={statusData.cloud_status}
              />
            </div>
          </div>
        </Card>
      ) : null}

      {/* Top Summary Cards — Strictly separating Cloud Verified vs Local Simulation */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-[#64748B]">
            <span>Cloud Verified Traces</span>
            <GitBranch className="w-4 h-4 text-[#2563EB]" />
          </div>
          <div className="mt-2 text-2xl font-bold text-[#172B4D]">
            {summary.cloud_traces}
          </div>
          <p className="text-[11px] text-[#64748B] mt-1">
            Local Simulations: {summary.local_executions}
          </p>
        </Card>
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-[#64748B]">
            <span>Successful Cloud Traces</span>
            <CheckCircle2 className="w-4 h-4 text-[#0F766E]" />
          </div>
          <div className="mt-2 text-2xl font-bold text-[#0F766E]">
            {summary.cloud_success}
          </div>
          <p className="text-[11px] text-[#64748B] mt-1">
            Total Success Runs: {summary.success}
          </p>
        </Card>
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-[#64748B]">
            <span>Failed Cloud Traces</span>
            <XCircle className="w-4 h-4 text-[#B91C1C]" />
          </div>
          <div className="mt-2 text-2xl font-bold text-[#B91C1C]">
            {summary.cloud_failed}
          </div>
          <p className="text-[11px] text-[#64748B] mt-1">
            Total Failure Runs: {summary.failed}
          </p>
        </Card>
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-[#64748B]">
            <span>Handoff Cloud Traces</span>
            <ShieldAlert className="w-4 h-4 text-[#B45309]" />
          </div>
          <div className="mt-2 text-2xl font-bold text-[#B45309]">
            {summary.cloud_handoff}
          </div>
          <p className="text-[11px] text-[#64748B] mt-1">
            Total Handoff Runs: {summary.handoff}
          </p>
        </Card>
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-[#64748B]">
            <span>Verified Public Links</span>
            <Share2 className="w-4 h-4 text-[#2563EB]" />
          </div>
          <div className="mt-2 text-2xl font-bold text-[#172B4D]">
            {summary.shared} / {summary.cloud_traces}
          </div>
          <p className="text-[11px] text-[#64748B] mt-1">
            Only verified cloud URLs counted
          </p>
        </Card>
      </div>

      {/* Individual Scenario Triggers */}
      <Card className="p-4 flex flex-wrap items-center gap-2">
        <span className="text-xs font-semibold text-[#172B4D] mr-2">
          Individual Scenarios:
        </span>
        <Button
          size="sm"
          variant="secondary"
          disabled={anyRunning}
          onClick={() => runMutation.mutate("/observability/run-success-test")}
        >
          Run Successful Test
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={anyRunning}
          onClick={() => runMutation.mutate("/observability/run-failure-test")}
        >
          Run Failed Test
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={anyRunning}
          onClick={() => runMutation.mutate("/observability/run-handoff-test")}
        >
          Run Human Handoff Test
        </Button>
      </Card>

      {/* Trace Table */}
      <Card className="p-5">
        {tracesLoading ? (
          <Skeleton className="h-64" />
        ) : isError ? (
          <EmptyState
            title="Failed to load trace records"
            description="Check that the backend API is reachable and your session is valid."
          />
        ) : traces.length === 0 ? (
          <EmptyState
            icon={<GitBranch className="w-8 h-8" />}
            title="No trace tests executed yet"
            description="Click 'Run All Trace Tests' above to execute Success, Controlled Failure, and Human Handoff workflows."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#E2E8F0] text-[#64748B]">
                  <th className="py-2.5 pr-3 font-semibold">Execution</th>
                  <th className="py-2.5 pr-3 font-semibold">Agent</th>
                  <th className="py-2.5 pr-3 font-semibold">Status &amp; Mode</th>
                  <th className="py-2.5 pr-3 font-semibold">Run ID</th>
                  <th className="py-2.5 pr-3 font-semibold">Created At</th>
                  <th className="py-2.5 pr-3 font-semibold">Project</th>
                  <th className="py-2.5 font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {traces.map((t) => {
                  const statusBadgeKey =
                    t.execution_status === "success"
                      ? "confirmed"
                      : t.execution_status === "failed"
                      ? "human_handoff"
                      : "waiting";
                  const statusLabel =
                    t.execution_status === "success"
                      ? "Success"
                      : t.execution_status === "failed"
                      ? "Failed"
                      : "Handoff";
                  const modeBadge =
                    TRACE_MODE_BADGE[t.trace_mode] || TRACE_MODE_BADGE.local_simulation;

                  return (
                    <tr key={t.run_id} className="hover:bg-[#F7F9FC]/60">
                      <td className="py-3 pr-3">
                        <div className="font-semibold text-[#172B4D]">
                          {t.scenario}
                        </div>
                        {t.error_summary && (
                          <div className="text-[11px] text-[#64748B] max-w-xs truncate">
                            {t.error_summary}
                          </div>
                        )}
                      </td>
                      <td className="py-3 pr-3 text-[#475569] max-w-xs">
                        {t.executed_agents.join(" → ")}
                      </td>
                      <td className="py-3 pr-3">
                        <div className="flex flex-wrap gap-1.5">
                          <StatusBadge status={statusBadgeKey} label={statusLabel} />
                          <StatusBadge status={modeBadge.status} label={modeBadge.label} />
                        </div>
                      </td>
                      <td className="py-3 pr-3 font-mono text-[11px] text-[#172B4D]">
                        {t.run_id}
                      </td>
                      <td className="py-3 pr-3 text-[#64748B] whitespace-nowrap">
                        {t.created_at
                          ? new Date(t.created_at).toLocaleString()
                          : "-"}
                      </td>
                      <td className="py-3 pr-3 text-[#475569]">
                        {t.project_name}
                      </td>
                      <td className="py-3">
                        <div className="flex items-center gap-1.5">
                          {t.share_url ? (
                            <>
                              <a
                                href={t.share_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded text-xs font-medium bg-[#EFF6FF] text-[#2563EB] border border-[#BFDBFE] hover:bg-[#DBEAFE]"
                              >
                                <ExternalLink className="w-3 h-3" />
                                Open
                              </a>
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() => copyUrl(t.share_url)}
                              >
                                <Copy className="w-3 h-3" />
                                Copy Link
                              </Button>
                            </>
                          ) : (
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={shareMutation.isPending || !statusData?.connected}
                              title={
                                statusData?.connected
                                  ? "Generate shareable LangSmith URL"
                                  : "Connect LANGSMITH_API_KEY in .env first"
                              }
                              onClick={() => shareMutation.mutate(t.run_id)}
                            >
                              <Share2 className="w-3 h-3" />
                              Share
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
