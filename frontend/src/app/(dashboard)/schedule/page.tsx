"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarDays, PlusCircle } from "lucide-react";

import { useToast } from "@/components/providers/AppProviders";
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
import { ScheduleSlot, Technician, Visit } from "@/lib/types";

const SLOTS = ["10:00-12:00", "12:00-14:00", "14:00-16:00", "16:00-18:00"];

export default function SchedulePage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const [techFilter, setTechFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [dateFilter, setDateFilter] = useState<string>("");
  const [allocTarget, setAllocTarget] = useState<ScheduleSlot | null>(null);
  const [selectedVisitId, setSelectedVisitId] = useState<number>(0);

  const queryParams = new URLSearchParams();
  if (techFilter) queryParams.set("technician_id", techFilter);
  if (statusFilter) queryParams.set("status", statusFilter);
  if (dateFilter) queryParams.set("service_date", dateFilter);

  const { data: technicians } = useQuery<Technician[]>({
    queryKey: ["technicians", dateFilter],
    queryFn: () =>
      apiFetch<Technician[]>(
        `/technicians${dateFilter ? `?service_date=${dateFilter}` : ""}`
      ),
  });

  const { data: slots, isLoading } = useQuery<ScheduleSlot[]>({
    queryKey: ["schedule", techFilter, statusFilter, dateFilter],
    queryFn: () =>
      apiFetch<ScheduleSlot[]>(
        `/schedule${queryParams.toString() ? `?${queryParams.toString()}` : ""}`
      ),
  });

  const { data: visits } = useQuery<Visit[]>({
    queryKey: ["visits"],
    queryFn: () => apiFetch<Visit[]>("/visits"),
  });

  const allocateMutation = useMutation({
    mutationFn: (payload: {
      visit_id: number;
      technician_id: number;
      service_date: string;
      slot_id: string;
    }) =>
      apiFetch("/schedule/allocate", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      toast("Technician slot assigned cleanly.", "success");
      setAllocTarget(null);
      queryClient.invalidateQueries();
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  const groupedByTech = (technicians || [])
    .filter((t) => !techFilter || String(t.id) === techFilter)
    .map((tech) => ({
      tech,
      slots: SLOTS.map((slotId) =>
        (slots || []).find(
          (s) => s.technician_id === tech.id && s.slot_id === slotId
        )
      ),
    }));

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#172B4D]">
            Technician Schedule &amp; Slot Matrix
          </h1>
          <p className="text-sm text-[#64748B]">
            PostgreSQL enforces UNIQUE(technician_id, service_date, slot_id) so two visits can never overlap.
          </p>
        </div>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-semibold text-[#172B4D] mb-1">
              Technician
            </label>
            <Select
              value={techFilter}
              onChange={(e) => setTechFilter(e.target.value)}
            >
              <option value="">All 3 Technicians</option>
              {(technicians || []).map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} ({t.service_area})
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#172B4D] mb-1">
              Slot / Visit Status
            </label>
            <Select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="">All Statuses</option>
              <option value="available">Open Slots Only</option>
              <option value="confirmed">Confirmed</option>
              <option value="scheduled">Scheduled</option>
              <option value="no_answer">No Answer</option>
              <option value="human_handoff">Human Handoff</option>
              <option value="rescheduled">Rescheduled</option>
            </Select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#172B4D] mb-1">
              Service Date (Optional)
            </label>
            <Input
              type="date"
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value)}
            />
          </div>
        </div>
      </Card>

      {isLoading ? (
        <Skeleton className="h-80" />
      ) : groupedByTech.length === 0 ? (
        <EmptyState
          icon={<CalendarDays className="w-8 h-8" />}
          title="No schedule slots match the current filters"
          description="Clear one of the filters to inspect all technician slots."
        />
      ) : (
        <div className="space-y-4">
          {groupedByTech.map(({ tech, slots: techSlots }) => (
            <Card key={tech.id} className="p-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-[#E2E8F0]">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-base font-semibold text-[#172B4D]">
                      {tech.name}
                    </h2>
                    <span className="px-2 py-0.5 rounded text-xs font-medium bg-[#EFF6FF] text-[#2563EB] border border-[#BFDBFE]">
                      {tech.service_area}
                    </span>
                  </div>
                  <p className="text-xs text-[#64748B] mt-0.5">
                    Supported Appliances: {tech.supported_appliances.join(", ")} ·{" "}
                    {tech.phone_masked}
                  </p>
                </div>
                <div className="text-xs font-semibold text-[#172B4D]">
                  Workload: {tech.assigned_count} / 4 slots booked
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-4">
                {techSlots.map((slot, idx) => {
                  const slotLabel = SLOTS[idx];
                  if (!slot) {
                    return (
                      <div
                        key={slotLabel}
                        className="p-3 rounded-md border border-dashed border-[#E2E8F0] bg-[#F7F9FC]/40 text-xs text-[#64748B]"
                      >
                        <div className="font-semibold text-[#172B4D]">
                          {slotLabel}
                        </div>
                        <p className="mt-1">Filtered out</p>
                      </div>
                    );
                  }

                  if (!slot.is_booked) {
                    return (
                      <div
                        key={slot.slot_id}
                        className="p-3.5 rounded-md border border-dashed border-[#A7F3D0] bg-[#ECFDF5]/40 flex flex-col justify-between gap-3"
                      >
                        <div>
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-bold text-[#0F766E]">
                              {slot.slot_id}
                            </span>
                            <span className="text-[11px] font-medium text-[#0F766E]">
                              Available
                            </span>
                          </div>
                          <p className="text-xs text-[#475569] mt-1.5">
                            Open capacity for {tech.service_area}
                          </p>
                        </div>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            setAllocTarget(slot);
                            setSelectedVisitId(visits?.[0]?.id || 0);
                          }}
                        >
                          <PlusCircle className="w-3.5 h-3.5 text-[#2563EB]" />
                          Assign Visit
                        </Button>
                      </div>
                    );
                  }

                  return (
                    <div
                      key={slot.slot_id}
                      className="p-3.5 rounded-md border border-[#E2E8F0] bg-white flex flex-col justify-between gap-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-[#172B4D]">
                          {slot.slot_id}
                        </span>
                        <StatusBadge status={slot.visit_status || "scheduled"} />
                      </div>
                      <div className="space-y-0.5 text-xs">
                        <p className="font-semibold text-[#172B4D]">
                          {slot.customer_name}
                        </p>
                        <p className="text-[#475569]">{slot.appliance}</p>
                        <p className="text-[11px] text-[#64748B]">
                          {slot.address_landmark || "Landmark pending"}
                        </p>
                      </div>
                      <div className="text-[11px] text-[#64748B] pt-1 border-t border-[#E2E8F0]">
                        Visit #{slot.visit_id}
                      </div>
                    </div>
                  );
                })}
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={Boolean(allocTarget)}
        onClose={() => setAllocTarget(null)}
        title={`Assign Visit to ${allocTarget?.technician_name} (${allocTarget?.slot_id})`}
        maxWidth="max-w-md"
      >
        {allocTarget && (
          <div className="space-y-4">
            <p className="text-xs text-[#475569]">
              Date: <strong>{allocTarget.service_date}</strong> · Area:{" "}
              <strong>{allocTarget.service_area}</strong>
            </p>
            <div>
              <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                Select Visit to Move / Assign
              </label>
              <Select
                value={selectedVisitId}
                onChange={(e) => setSelectedVisitId(Number(e.target.value))}
              >
                {(visits || []).map((v) => (
                  <option key={v.id} value={v.id}>
                    #{v.id} · {v.customer_name} ({v.appliance} · {v.status})
                  </option>
                ))}
              </Select>
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setAllocTarget(null)}>
                Cancel
              </Button>
              <Button
                disabled={!selectedVisitId || allocateMutation.isPending}
                onClick={() =>
                  allocateMutation.mutate({
                    visit_id: selectedVisitId,
                    technician_id: allocTarget.technician_id,
                    service_date: allocTarget.service_date,
                    slot_id: allocTarget.slot_id,
                  })
                }
              >
                {allocateMutation.isPending ? "Assigning..." : "Confirm Slot"}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

