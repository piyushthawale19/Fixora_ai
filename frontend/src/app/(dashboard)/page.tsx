"use client";

import React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CalendarCheck,
  Clock,
  PhoneCall,
  PhoneMissed,
  RefreshCw,
  ShieldAlert,
  Users,
  Wrench,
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
import { DashboardSummary } from "@/lib/types";

export default function DashboardPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const { data, isLoading, isError } = useQuery<DashboardSummary>({
    queryKey: ["dashboard-summary"],
    queryFn: () => apiFetch<DashboardSummary>("/dashboard/summary"),
  });

  const resetMutation = useMutation({
    mutationFn: () => apiFetch("/demo/reset", { method: "POST" }),
    onSuccess: () => {
      toast("Demo data reset to initial 10 visits, 3 technicians, and 4 waitlist entries.", "success");
      queryClient.invalidateQueries();
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-10 w-72" />
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
          {Array.from({ length: 10 }).map((_, idx) => (
            <Skeleton key={idx} className="h-24" />
          ))}
        </div>
        <Skeleton className="h-64" />
      </div>
    );
  }

  if (isError || !data) {
    return (
      <EmptyState
        title="Unable to load dashboard summary"
        description="Verify the FastAPI backend is running and your session is active."
      />
    );
  }

  const kpis = [
    { label: "Total Visits", value: data.total_visits, icon: CalendarCheck, tone: "blue" },
    { label: "Confirmed Visits", value: data.confirmed_visits, icon: CalendarCheck, tone: "success" },
    { label: "Pending Confirmations", value: data.pending_confirmations, icon: Clock, tone: "warning" },
    { label: "Cancellation Requests", value: data.cancellation_requests, icon: XCircle, tone: "neutral" },
    { label: "Rescheduling Requests", value: data.rescheduling_requests, icon: RefreshCw, tone: "warning" },
    { label: "No-Answer Calls", value: data.no_answer_calls, icon: PhoneMissed, tone: "warning" },
    { label: "Available Technicians", value: data.available_technicians, icon: Wrench, tone: "blue" },
    { label: "Waiting-List Customers", value: data.waiting_list_customers, icon: Users, tone: "blue" },
    { label: "Urgent Cases", value: data.urgent_cases, icon: ShieldAlert, tone: "danger" },
    { label: "Human Handoffs", value: data.human_handoffs, icon: AlertTriangle, tone: "danger" },
  ];

  const toneText: Record<string, string> = {
    blue: "text-[#2563EB]",
    success: "text-[#0F766E]",
    warning: "text-[#B45309]",
    danger: "text-[#B91C1C]",
    neutral: "text-[#475569]",
  };

  const maxStatusCount = Math.max(
    ...data.status_distribution.map((s) => s.count),
    1
  );

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#172B4D]">
            Operations Dashboard
          </h1>
          <p className="text-sm text-[#64748B]">
            Tomorrow&apos;s Service Date:{" "}
            <span className="font-semibold text-[#172B4D]">
              {data.service_date}
            </span>{" "}
            ({data.timezone})
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => resetMutation.mutate()}
            disabled={resetMutation.isPending}
          >
            <RefreshCw className="w-3.5 h-3.5" />
            {resetMutation.isPending ? "Resetting..." : "Reset Demo Data"}
          </Button>
          <Link href="/campaign">
            <Button size="sm">
              <PhoneCall className="w-3.5 h-3.5" />
              Open Call Campaign
            </Button>
          </Link>
        </div>
      </div>

      {/* 10 Key Metric Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <Card key={kpi.label} className="p-4 flex flex-col justify-between">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-[#64748B]">
                  {kpi.label}
                </span>
                <Icon className={`w-4 h-4 shrink-0 ${toneText[kpi.tone]}`} />
              </div>
              <div className="mt-2 text-2xl font-bold text-[#172B4D]">
                {kpi.value}
              </div>
            </Card>
          );
        })}
      </div>

      {/* Important Alerts */}
      {data.alerts.length > 0 && (
        <Card className="p-4 border-[#FECACA] bg-[#FEF2F2]/60">
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-[#B91C1C]" />
              <h2 className="text-sm font-semibold text-[#172B4D]">
                Active Escalations &amp; Safety Alerts
              </h2>
            </div>
            <Link
              href="/agents"
              className="text-xs font-medium text-[#2563EB] hover:underline"
            >
              Review Handoff Queue
            </Link>
          </div>
          <div className="space-y-2">
            {data.alerts.map((alert) => (
              <div
                key={alert.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 bg-white border border-[#FECACA] rounded-md px-3 py-2 text-xs"
              >
                <div className="flex items-center gap-2">
                  <StatusBadge status={alert.severity} />
                  <span className="font-semibold text-[#172B4D]">
                    {alert.title}:
                  </span>
                  <span className="text-[#475569]">{alert.message}</span>
                </div>
                <span className="text-[#64748B] shrink-0">
                  Visit #{alert.visit_id}
                </span>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Middle Grid: Status Distribution + Technician Availability */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-[#172B4D]">
              Appointment Status Distribution
            </h2>
            <Link
              href="/campaign"
              className="text-xs font-medium text-[#2563EB] hover:underline"
            >
              View all 10 visits
            </Link>
          </div>
          <div className="space-y-3">
            {data.status_distribution.map((row) => (
              <div key={row.status} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <StatusBadge status={row.status} />
                  <span className="font-semibold text-[#172B4D]">
                    {row.count} visit{row.count === 1 ? "" : "s"}
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-[#F1F5F9] overflow-hidden">
                  <div
                    className="h-full rounded-full bg-[#2563EB]"
                    style={{
                      width: `${Math.round((row.count / maxStatusCount) * 100)}%`,
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-[#172B4D]">
              Technician Availability ({data.service_date})
            </h2>
            <Link
              href="/schedule"
              className="text-xs font-medium text-[#2563EB] hover:underline"
            >
              Manage schedule
            </Link>
          </div>
          <div className="space-y-3">
            {data.technician_summary.map((tech) => (
              <div
                key={tech.id}
                className="p-3 rounded-md border border-[#E2E8F0] bg-[#F7F9FC]/60 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-[#172B4D]">
                      {tech.name}
                    </span>
                    <span className="text-xs text-[#64748B]">
                      · {tech.service_area}
                    </span>
                  </div>
                  <p className="text-xs text-[#64748B] mt-0.5">
                    Skills: {tech.supported_appliances.join(", ")}
                  </p>
                </div>
                <div className="text-left sm:text-right">
                  <p className="text-xs font-semibold text-[#172B4D]">
                    {tech.assigned_count} / 4 slots booked
                  </p>
                  <p className="text-[11px] text-[#0F766E]">
                    {tech.available_slots.length > 0
                      ? `Open: ${tech.available_slots.join(", ")}`
                      : "Fully booked"}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Recent Call Activity + Waiting List Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-[#172B4D]">
              Recent Simulated Call Activity
            </h2>
            <Link
              href="/call-logs"
              className="text-xs font-medium text-[#2563EB] hover:underline"
            >
              Full call history
            </Link>
          </div>
          {data.recent_calls.length === 0 ? (
            <EmptyState
              title="No calls recorded yet"
              description="Start a simulated campaign or use the Call Simulator to record responses."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-[#E2E8F0] text-[#64748B]">
                    <th className="py-2 pr-3 font-semibold">Customer</th>
                    <th className="py-2 pr-3 font-semibold">Appliance</th>
                    <th className="py-2 pr-3 font-semibold">Result</th>
                    <th className="py-2 pr-3 font-semibold">Agent Decision</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E2E8F0]">
                  {data.recent_calls.map((c) => (
                    <tr key={c.id}>
                      <td className="py-2.5 pr-3 font-medium text-[#172B4D]">
                        {c.customer_name}
                      </td>
                      <td className="py-2.5 pr-3 text-[#475569]">{c.appliance}</td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge status={c.response_type} />
                      </td>
                      <td className="py-2.5 pr-3 text-[#475569]">
                        {c.decision_reason || c.agent_decision || "-"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card className="p-5 flex flex-col justify-between">
          <div>
            <h2 className="text-base font-semibold text-[#172B4D] mb-2">
              Waiting-List Summary
            </h2>
            <p className="text-xs text-[#64748B] mb-4">
              Customers waiting for a compatible slot in their service area.
            </p>
            <div className="p-4 rounded-lg bg-[#EFF6FF] border border-[#BFDBFE]">
              <div className="text-3xl font-bold text-[#2563EB]">
                {data.waiting_list_customers}
              </div>
              <p className="text-xs text-[#172B4D] font-medium mt-1">
                Active customers on waiting list
              </p>
            </div>
          </div>
          <div className="mt-4 pt-4 border-t border-[#E2E8F0] space-y-2">
            <Link href="/waiting-list" className="block">
              <Button variant="secondary" className="w-full" size="sm">
                Allocate Released Slots
              </Button>
            </Link>
            <Link href="/agents" className="block">
              <Button variant="outline" className="w-full" size="sm">
                View LangGraph &amp; 8 Test Cases
              </Button>
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
}

