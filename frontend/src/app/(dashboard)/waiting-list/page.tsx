"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRightLeft, CheckCircle2, Users } from "lucide-react";

import { useToast } from "@/components/providers/AppProviders";
import {
  Button,
  Card,
  EmptyState,
  Modal,
  Select,
  Skeleton,
  StatusBadge,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { Technician, WaitingListItem } from "@/lib/types";

const SLOTS = ["10:00-12:00", "12:00-14:00", "14:00-16:00", "16:00-18:00"];

export default function WaitingListPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const [selectedEntry, setSelectedEntry] = useState<WaitingListItem | null>(null);
  const [chosenSlot, setChosenSlot] = useState<string>("");
  const [chosenTechId, setChosenTechId] = useState<string>("");

  const { data: items, isLoading } = useQuery<WaitingListItem[]>({
    queryKey: ["waiting-list"],
    queryFn: () => apiFetch<WaitingListItem[]>("/waiting-list"),
  });

  const { data: technicians } = useQuery<Technician[]>({
    queryKey: ["technicians"],
    queryFn: () => apiFetch<Technician[]>("/technicians"),
  });

  const allocateMutation = useMutation({
    mutationFn: (payload: {
      waiting_list_id: number;
      technician_id?: number;
      slot_id?: string;
    }) =>
      apiFetch<{ message: string }>("/waiting-list/allocate", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (res) => {
      toast(res.message, "success");
      setSelectedEntry(null);
      queryClient.invalidateQueries();
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-[#172B4D]">
          Waiting List &amp; Released-Slot Allocation
        </h1>
        <p className="text-sm text-[#64748B]">
          Allocates open or released slots only after verifying technician availability, service area, appliance skill, preferred slot, and conflict locks.
        </p>
      </div>

      <Card className="p-4 bg-[#EFF6FF]/60 border-[#BFDBFE] text-xs text-[#172B4D]">
        <strong>How to test released-slot allocation:</strong> First cancel or reschedule a visit in{" "}
        <strong>West Delhi</strong> (or try allocating Neha Kapoor directly into South Delhi&apos;s open 16:00-18:00 slot). Occupied or incompatible slots are strictly rejected by the backend.
      </Card>

      {isLoading ? (
        <Skeleton className="h-64" />
      ) : !items || items.length === 0 ? (
        <EmptyState
          icon={<Users className="w-8 h-8" />}
          title="No waiting-list entries"
          description="Reset demo data from the dashboard to load the 4 mock waiting-list customers."
        />
      ) : (
        <Card className="p-5 overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-[#E2E8F0] text-[#64748B]">
                <th className="py-2.5 pr-3 font-semibold">Customer</th>
                <th className="py-2.5 pr-3 font-semibold">Appliance</th>
                <th className="py-2.5 pr-3 font-semibold">Service Area</th>
                <th className="py-2.5 pr-3 font-semibold">Preferred Time</th>
                <th className="py-2.5 pr-3 font-semibold">Priority</th>
                <th className="py-2.5 pr-3 font-semibold">Waiting Status</th>
                <th className="py-2.5 pr-3 font-semibold">Allocation</th>
                <th className="py-2.5 font-semibold">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E2E8F0]">
              {items.map((w) => (
                <tr key={w.id} className="hover:bg-[#F7F9FC]/60">
                  <td className="py-3 pr-3">
                    <div className="font-semibold text-[#172B4D]">
                      {w.customer_name}
                    </div>
                    <div className="text-[11px] text-[#64748B] font-mono">
                      {w.customer_phone_masked}
                    </div>
                  </td>
                  <td className="py-3 pr-3 text-[#172B4D] font-medium">
                    {w.appliance}
                  </td>
                  <td className="py-3 pr-3 text-[#475569]">{w.service_area}</td>
                  <td className="py-3 pr-3 text-[#172B4D] font-medium">
                    {w.preferred_slot}
                  </td>
                  <td className="py-3 pr-3">
                    <StatusBadge status={w.priority} />
                  </td>
                  <td className="py-3 pr-3">
                    <StatusBadge status={w.status} />
                  </td>
                  <td className="py-3 pr-3 text-[#475569]">
                    {w.allocated_visit_id ? (
                      <span className="inline-flex items-center gap-1 text-[#0F766E] font-medium">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        Visit #{w.allocated_visit_id}
                      </span>
                    ) : (
                      "Unassigned"
                    )}
                  </td>
                  <td className="py-3">
                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        disabled={w.status !== "waiting" || allocateMutation.isPending}
                        onClick={() =>
                          allocateMutation.mutate({ waiting_list_id: w.id })
                        }
                      >
                        <ArrowRightLeft className="w-3.5 h-3.5" />
                        Auto-Allocate
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={w.status !== "waiting"}
                        onClick={() => {
                          setSelectedEntry(w);
                          setChosenSlot(w.preferred_slot);
                          setChosenTechId("");
                        }}
                      >
                        Choose Slot
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <Modal
        open={Boolean(selectedEntry)}
        onClose={() => setSelectedEntry(null)}
        title={`Allocate Slot for ${selectedEntry?.customer_name}`}
        maxWidth="max-w-md"
      >
        {selectedEntry && (
          <div className="space-y-4">
            <div className="text-xs text-[#475569] space-y-1 p-3 rounded bg-[#F7F9FC] border border-[#E2E8F0]">
              <p>
                <strong>Appliance:</strong> {selectedEntry.appliance}
              </p>
              <p>
                <strong>Area:</strong> {selectedEntry.service_area}
              </p>
              <p>
                <strong>Preferred Slot:</strong> {selectedEntry.preferred_slot}
              </p>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                Target Slot
              </label>
              <Select
                value={chosenSlot}
                onChange={(e) => setChosenSlot(e.target.value)}
              >
                {SLOTS.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                Technician (Auto-match if blank)
              </label>
              <Select
                value={chosenTechId}
                onChange={(e) => setChosenTechId(e.target.value)}
              >
                <option value="">Auto-match compatible technician</option>
                {(technicians || []).map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} ({t.service_area} · Open: {t.available_slots.join(", ") || "None"})
                  </option>
                ))}
              </Select>
            </div>

            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setSelectedEntry(null)}>
                Cancel
              </Button>
              <Button
                disabled={allocateMutation.isPending}
                onClick={() =>
                  allocateMutation.mutate({
                    waiting_list_id: selectedEntry.id,
                    slot_id: chosenSlot,
                    technician_id: chosenTechId ? Number(chosenTechId) : undefined,
                  })
                }
              >
                {allocateMutation.isPending ? "Checking..." : "Allocate Slot"}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

