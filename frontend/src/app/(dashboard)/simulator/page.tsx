"use client";

import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Mic, MicOff, PhoneCall, PhoneMissed, Send } from "lucide-react";

import { useToast } from "@/components/providers/AppProviders";
import {
  Button,
  Card,
  Select,
  StatusBadge,
  Textarea,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { AgentWorkflowResult, Visit } from "@/lib/types";

const INITIAL_PROMPT =
  "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.";

const KEYPAD_KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"];

const SCENARIO_PRESETS = [
  { label: "TC-1: Press 7 (Wrong Key)", keypad: "7", message: "", noAnswer: false },
  { label: "TC-2: No Answer", keypad: "", message: "", noAnswer: true },
  {
    label: "TC-3: Press 1 then 'Not Home'",
    keypad: "1",
    message: "Actually, I will not be home tomorrow.",
    noAnswer: false,
  },
  {
    label: "TC-4: Ambiguous 'After Lunch'",
    keypad: "3",
    message: "Come sometime after lunch, maybe. Near City Mall.",
    noAnswer: false,
  },
  {
    label: "TC-5: Request Full Slot 12:00-14:00",
    keypad: "3",
    message: "Please reschedule to 12:00-14:00, landmark Behind Central Park.",
    noAnswer: false,
  },
  {
    label: "TC-6: Burning Smell (Urgent)",
    keypad: "1",
    message: "There is a strong burning smell and smoke near the plug!",
    noAnswer: false,
  },
  {
    label: "TC-7: 'How much will repair cost?'",
    keypad: "1",
    message: "How much will the repair cost? Landmark Near City Mall.",
    noAnswer: false,
  },
  {
    label: "TC-8: 'Do not call me again'",
    keypad: "",
    message: "Do not call me again.",
    noAnswer: false,
  },
  {
    label: "Hindi Confirm (10:00-12:00)",
    keypad: "1",
    message:
      "मेरी वाशिंग मशीन पानी नहीं निकाल रही है, लैंडमार्क हनुमान मंदिर के पास, सुबह 10:00-12:00।",
    noAnswer: false,
  },
];

export default function CallSimulatorPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const { data: visits } = useQuery<Visit[]>({
    queryKey: ["visits"],
    queryFn: () => apiFetch<Visit[]>("/visits"),
  });

  const [selectedVisitId, setSelectedVisitId] = useState<number>(1);
  const [keypadInput, setKeypadInput] = useState<string>("");
  const [customerMessage, setCustomerMessage] = useState<string>("");
  const [language, setLanguage] = useState<"English" | "Hindi">("English");
  const [listening, setListening] = useState(false);
  const [simResult, setSimResult] = useState<AgentWorkflowResult | null>(null);

  useEffect(() => {
    const paramId = Number(new URLSearchParams(window.location.search).get("visitId"));
    if (paramId && visits?.some((v) => v.id === paramId)) {
      setSelectedVisitId(paramId);
      return;
    }
    if (visits && visits.length > 0 && !visits.some((v) => v.id === selectedVisitId)) {
      setSelectedVisitId(visits[0].id);
    }
  }, [visits, selectedVisitId]);

  const activeVisit = visits?.find((v) => v.id === selectedVisitId);

  const simMutation = useMutation({
    mutationFn: (payload: {
      visit_id: number;
      keypad_input?: string | null;
      customer_message?: string | null;
      no_answer?: boolean;
      language?: string;
    }) =>
      apiFetch<AgentWorkflowResult>("/calls/simulate", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (res) => {
      setSimResult(res);
      toast(`LangGraph completed: ${res.decision.decision}`, res.interrupted_for_human ? "error" : "success");
      queryClient.invalidateQueries();
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  function startSpeechInput() {
    const SpeechRecognition =
      (window as unknown as Record<string, unknown>).SpeechRecognition ||
      (window as unknown as Record<string, unknown>).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      toast("Browser speech recognition unavailable — please type response below.", "info");
      return;
    }
    try {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const recog = new (SpeechRecognition as any)();
      recog.lang = language === "Hindi" ? "hi-IN" : "en-IN";
      recog.interimResults = false;
      setListening(true);
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      recog.onresult = (ev: any) => {
        const text = ev.results?.[0]?.[0]?.transcript || "";
        setCustomerMessage((prev) => (prev ? `${prev} ${text}` : text));
        setListening(false);
      };
      recog.onerror = () => setListening(false);
      recog.onend = () => setListening(false);
      recog.start();
    } catch {
      setListening(false);
      toast("Could not start microphone input.", "error");
    }
  }

  function runSimulation(noAnswer = false) {
    if (!activeVisit) return;
    simMutation.mutate({
      visit_id: activeVisit.id,
      keypad_input: keypadInput || null,
      customer_message: customerMessage || null,
      no_answer: noAnswer,
      language,
    });
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-[#172B4D]">
          Interactive Call Simulator
        </h1>
        <p className="text-sm text-[#64748B]">
          Simulate DTMF keypad inputs, English/Hindi voice transcripts, and inspect live LangGraph agent decisions.
        </p>
      </div>

      {/* Quick Scenario Presets */}
      <Card className="p-4">
        <p className="text-xs font-semibold text-[#172B4D] mb-2">
          Assignment Test Scenario Quick-Fill
        </p>
        <div className="flex flex-wrap gap-2">
          {SCENARIO_PRESETS.map((preset) => (
            <button
              key={preset.label}
              type="button"
              onClick={() => {
                setKeypadInput(preset.keypad);
                setCustomerMessage(preset.message);
                if (preset.label.includes("Hindi")) setLanguage("Hindi");
                else setLanguage("English");
                if (preset.noAnswer && activeVisit) {
                  simMutation.mutate({
                    visit_id: activeVisit.id,
                    no_answer: true,
                  });
                }
              }}
              className="px-2.5 py-1.5 rounded-md text-xs font-medium bg-[#F7F9FC] hover:bg-[#EFF6FF] text-[#172B4D] border border-[#E2E8F0] hover:border-[#BFDBFE] transition-colors cursor-pointer"
            >
              {preset.label}
            </button>
          ))}
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Phone Dialer & Inputs */}
        <Card className="p-5 lg:col-span-5 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[#172B4D] mb-1">
              Select Scheduled Visit
            </label>
            <Select
              value={selectedVisitId}
              onChange={(e) => setSelectedVisitId(Number(e.target.value))}
            >
              {(visits || []).map((v) => (
                <option key={v.id} value={v.id}>
                  #{v.id} · {v.customer_name} ({v.appliance} · {v.slot_id} · {v.status})
                </option>
              ))}
            </Select>
          </div>

          {activeVisit && (
            <div className="p-3 rounded-md bg-[#F7F9FC] border border-[#E2E8F0] text-xs space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#172B4D]">
                  {activeVisit.customer_name}
                </span>
                <StatusBadge status={activeVisit.status} />
              </div>
              <p className="text-[#475569]">
                {activeVisit.appliance} · {activeVisit.service_area} ·{" "}
                {activeVisit.slot_id}
              </p>
              <p className="text-[#64748B]">
                Technician: {activeVisit.assigned_technician_name || "Unassigned"} ·{" "}
                Phone: {activeVisit.customer_phone_masked}
              </p>
            </div>
          )}

          {/* Simulated Phone Screen */}
          <div className="rounded-lg border border-[#CBD5E1] bg-[#F7F9FC] p-4 space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-[#2563EB] flex items-center gap-1.5">
                <PhoneCall className="w-3.5 h-3.5" /> Simulated IVR Prompt
              </span>
              <span className="font-mono text-[#172B4D] bg-white px-2 py-0.5 rounded border border-[#E2E8F0]">
                DTMF: {keypadInput || "None"}
              </span>
            </div>
            <p className="text-xs text-[#172B4D] bg-white p-3 rounded border border-[#E2E8F0]">
              &ldquo;{INITIAL_PROMPT}&rdquo;
            </p>

            {/* Keypad 1-9, 0, *, # */}
            <div className="grid grid-cols-3 gap-2 max-w-[240px] mx-auto pt-1">
              {KEYPAD_KEYS.map((key) => {
                const selected = keypadInput === key;
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setKeypadInput(selected ? "" : key)}
                    className={`h-10 rounded-md font-semibold text-sm border transition-colors cursor-pointer ${selected
                        ? "bg-[#2563EB] text-white border-[#2563EB]"
                        : "bg-white text-[#172B4D] border-[#E2E8F0] hover:bg-[#EFF6FF]"
                      }`}
                  >
                    {key}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Voice / Text Customer Response */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="text-xs font-semibold text-[#172B4D]">
                Simulated Customer Response (English / Hindi)
              </label>
              <div className="flex items-center gap-2">
                <Select
                  value={language}
                  onChange={(e) => setLanguage(e.target.value as "English" | "Hindi")}
                  className="w-28 py-1 text-xs"
                >
                  <option value="English">English</option>
                  <option value="Hindi">Hindi</option>
                </Select>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={startSpeechInput}
                  title="Optional browser Speech-to-Text"
                >
                  {listening ? (
                    <MicOff className="w-3.5 h-3.5 text-[#B91C1C]" />
                  ) : (
                    <Mic className="w-3.5 h-3.5 text-[#2563EB]" />
                  )}
                </Button>
              </div>
            </div>
            <Textarea
              rows={3}
              placeholder="Type what the customer says (e.g. 'Machine is not draining water, near City Mall, 14:00-16:00')"
              value={customerMessage}
              onChange={(e) => setCustomerMessage(e.target.value)}
            />
          </div>

          <div className="flex gap-2">
            <Button
              onClick={() => runSimulation(false)}
              disabled={simMutation.isPending || !activeVisit}
              className="flex-1"
            >
              <Send className="w-4 h-4" />
              {simMutation.isPending ? "Running Agents..." : "Simulate Response"}
            </Button>
            <Button
              variant="outline"
              onClick={() => runSimulation(true)}
              disabled={simMutation.isPending || !activeVisit}
            >
              <PhoneMissed className="w-4 h-4" />
              No Answer
            </Button>
          </div>
        </Card>

        {/* Right: Transcript, Extracted JSON & Next Decision */}
        <Card className="p-5 lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-[#172B4D]">
              Agent Output, Transcript &amp; Decision
            </h2>
            {simResult && (
              <div className="flex items-center gap-2">
                <StatusBadge status={simResult.calling_outcome} />
                <StatusBadge status={simResult.decision.decision} />
              </div>
            )}
          </div>

          {!simResult ? (
            <div className="p-8 text-center border border-dashed border-[#E2E8F0] rounded-lg bg-[#F7F9FC]/50 text-xs text-[#64748B]">
              Select a visit, press a keypad button or enter a customer message, and click{" "}
              <strong className="text-[#172B4D]">Simulate Response</strong> to inspect
              the LangGraph workflow.
            </div>
          ) : (
            <div className="space-y-4">
              <div className="p-3.5 rounded-md bg-[#EFF6FF] border border-[#BFDBFE]">
                <p className="text-xs font-semibold text-[#172B4D] mb-1">
                  Simulated Agent Reply
                </p>
                <p className="text-sm text-[#172B4D]">{simResult.agent_reply}</p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="p-3.5 rounded-md border border-[#E2E8F0] bg-white">
                  <p className="text-xs font-semibold text-[#172B4D] mb-1.5">
                    Decision Agent Outcome
                  </p>
                  <p className="text-xs text-[#475569]">
                    {simResult.decision.reason}
                  </p>
                  {simResult.decision.recommended_slots &&
                    simResult.decision.recommended_slots.length > 0 && (
                      <p className="text-xs text-[#2563EB] mt-2 font-medium">
                        Recommended Slots:{" "}
                        {simResult.decision.recommended_slots.join(", ")}
                      </p>
                    )}
                  {simResult.interrupted_for_human && (
                    <p className="text-xs text-[#B91C1C] mt-2 font-semibold">
                      Paused for Human Review (Handoff #{simResult.handoff_id})
                    </p>
                  )}
                </div>

                <div className="p-3.5 rounded-md border border-[#E2E8F0] bg-[#F7F9FC]">
                  <p className="text-xs font-semibold text-[#172B4D] mb-1.5">
                    Extracted Structured JSON
                  </p>
                  <pre className="text-[11px] text-[#172B4D] overflow-x-auto whitespace-pre-wrap">
                    {simResult.extracted_details
                      ? JSON.stringify(simResult.extracted_details, null, 2)
                      : "Detail Agent skipped for this call outcome."}
                  </pre>
                </div>
              </div>

              {simResult.rag_result && (
                <div className="p-3.5 rounded-md border border-[#E2E8F0] bg-[#FFFBEB]/60">
                  <p className="text-xs font-semibold text-[#172B4D] mb-1">
                    RAG Knowledge Lookup (Answered:{" "}
                    {simResult.rag_result.answered ? "Yes" : "No — Escalated"})
                  </p>
                  <p className="text-xs text-[#475569]">
                    {simResult.rag_result.answer}
                  </p>
                </div>
              )}

              <div>
                <p className="text-xs font-semibold text-[#172B4D] mb-1.5">
                  LangGraph Execution Trace (Thread: {simResult.thread_id})
                </p>
                <div className="flex flex-wrap gap-2">
                  {simResult.execution_trace.map((step, i) => (
                    <span
                      key={i}
                      className="px-2.5 py-1 rounded text-[11px] font-medium bg-[#F1F5F9] text-[#172B4D] border border-[#E2E8F0]"
                    >
                      {String(step.agent || "node")}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

