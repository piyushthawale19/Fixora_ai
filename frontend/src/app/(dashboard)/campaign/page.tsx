"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { PhoneCall, Play, Search } from "lucide-react";

import { useToast } from "@/components/providers/AppProviders";
import {
  Button,
  Card,
  EmptyState,
  Input,
  Skeleton,
  StatusBadge,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { AgentWorkflowResult, Visit } from "@/lib/types";

export default function CallCampaignPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [search, setSearch] = useState("");
  const [lastResult, setLastResult] = useState<AgentWorkflowResult | null>(null);

  const { data: visits, isLoading } = useQuery<Visit[]>({
    queryKey: ["visits"],
    queryFn: () => apiFetch<Visit[]>("/visits"),
  });

  const startCampaignMutation = useMutation({
    mutationFn: () =>
      apiFetch<{ processed: number }>("/campaigns/start", {
        method: "POST",
        body: JSON.stringify({}),
      }),
    onSuccess: (res) => {
      toast(`Simulated campaign processed ${res.processed} pending visits.`, "success");
      queryClient.invalidateQueries();
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  const quickSimMutation = useMutation({
    mutationFn: (payload: {
      visit_id: number;
      keypad_input?: string;
      no_answer?: boolean;
      customer_message?: string;
    }) =>
      apiFetch<AgentWorkflowResult>("/calls/simulate", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (res) => {
      setLastResult(res);
      toast(`Visit #${res.visit_id}: ${res.decision.decision.replace(/_/g, " ")}`, "info");
      queryClient.invalidateQueries();
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  const filtered = (visits || []).filter((v) => {
    const q = search.toLowerCase();
    return (
      !q ||
      v.customer_name.toLowerCase().includes(q) ||
      v.appliance.toLowerCase().includes(q) ||
      v.service_area.toLowerCase().includes(q) ||
      v.status.toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#172B4D]">
            Outbound Confirmation Call Campaign
          </h1>
          <p className="text-sm text-[#64748B]">
            Simulated IVR confirmation calls for tomorrow&apos;s 10 scheduled visits (no real phone calls placed).
          </p>
        </div>
        <Button
          onClick={() => startCampaignMutation.mutate()}
          disabled={startCampaignMutation.isPending}
        >
          <Play className="w-4 h-4" />
          {startCampaignMutation.isPending ? "Running Campaign..." : "Start Calling Campaign"}
        </Button>
      </div>

      {lastResult && (
        <Card className="p-4 border-[#BFDBFE] bg-[#EFF6FF]/60">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <p className="text-xs font-semibold text-[#172B4D]">
                Latest Simulated Call Feedback — Visit #{lastResult.visit_id}
              </p>
              <p className="text-xs text-[#475569] mt-1">{lastResult.agent_reply}</p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <StatusBadge status={lastResult.calling_outcome} />
              <StatusBadge status={lastResult.decision.decision} />
            </div>
          </div>
        </Card>
      )}

      <Card className="p-4">
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 mb-4">
          <div className="relative max-w-sm w-full">
            <Search className="w-4 h-4 text-[#64748B] absolute left-3 top-2.5" />
            <Input
              placeholder="Filter by customer, appliance, area, or status..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
          <span className="text-xs text-[#64748B]">
            Showing {filtered.length} of {visits?.length || 0} visits
          </span>
        </div>

        {isLoading ? (
          <Skeleton className="h-72" />
        ) : filtered.length === 0 ? (
          <EmptyState
            title="No visits match your filter"
            description="Try clearing the search box or resetting demo data."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#E2E8F0] text-[#64748B]">
                  <th className="py-2.5 pr-3 font-semibold">Customer</th>
                  <th className="py-2.5 pr-3 font-semibold">Contact (Masked)</th>
                  <th className="py-2.5 pr-3 font-semibold">Appliance &amp; Area</th>
                  <th className="py-2.5 pr-3 font-semibold">Slot</th>
                  <th className="py-2.5 pr-3 font-semibold">Status</th>
                  <th className="py-2.5 pr-3 font-semibold">Attempts</th>
                  <th className="py-2.5 pr-3 font-semibold">Last Call</th>
                  <th className="py-2.5 font-semibold">Simulate DTMF</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {filtered.map((v) => (
                  <tr key={v.id} className="hover:bg-[#F7F9FC]/70">
                    <td className="py-3 pr-3">
                      <div className="font-semibold text-[#172B4D]">
                        {v.customer_name}
                      </div>
                      <div className="text-[11px] text-[#64748B]">
                        {v.customer_language}
                        {v.customer_do_not_call && " · DNC Opt-Out"}
                      </div>
                    </td>
                    <td className="py-3 pr-3 font-mono text-[#475569]">
                      {v.customer_phone_masked}
                    </td>
                    <td className="py-3 pr-3">
                      <div className="text-[#172B4D] font-medium">{v.appliance}</div>
                      <div className="text-[11px] text-[#64748B]">{v.service_area}</div>
                    </td>
                    <td className="py-3 pr-3 font-medium text-[#172B4D]">
                      {v.slot_id}
                    </td>
                    <td className="py-3 pr-3">
                      <StatusBadge status={v.status} />
                    </td>
                    <td className="py-3 pr-3 text-[#172B4D] font-medium">
                      {v.call_attempts}
                    </td>
                    <td className="py-3 pr-3 text-[#64748B]">
                      {v.last_call_at
                        ? new Date(v.last_call_at).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })
                        : "Not called"}
                    </td>
                    <td className="py-3">
                      <div className="flex flex-wrap items-center gap-1">
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={quickSimMutation.isPending}
                          onClick={() =>
                            quickSimMutation.mutate({
                              visit_id: v.id,
                              keypad_input: "1",
                              customer_message: `Confirmed for ${v.slot_id}, landmark ${v.address_landmark}`,
                            })
                          }
                        >
                          1 Confirm
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={quickSimMutation.isPending}
                          onClick={() =>
                            quickSimMutation.mutate({
                              visit_id: v.id,
                              keypad_input: "2",
                            })
                          }
                        >
                          2 Cancel
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={quickSimMutation.isPending}
                          onClick={() =>
                            quickSimMutation.mutate({
                              visit_id: v.id,
                              keypad_input: "3",
                              customer_message: `Please reschedule ${v.appliance} to 16:00-18:00, landmark ${v.address_landmark}`,
                            })
                          }
                        >
                          3 Resched
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={quickSimMutation.isPending}
                          onClick={() =>
                            quickSimMutation.mutate({
                              visit_id: v.id,
                              keypad_input: "7",
                            })
                          }
                        >
                          7 Invalid
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={quickSimMutation.isPending}
                          onClick={() =>
                            quickSimMutation.mutate({
                              visit_id: v.id,
                              no_answer: true,
                            })
                          }
                        >
                          No Ans
                        </Button>
                        <Link href={`/simulator?visitId=${v.id}`}>
                          <Button size="sm" variant="ghost" title="Open interactive phone simulator">
                            <PhoneCall className="w-3.5 h-3.5 text-[#2563EB]" />
                          </Button>
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

