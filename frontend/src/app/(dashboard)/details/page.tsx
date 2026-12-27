"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Mic, MicOff, Sparkles } from "lucide-react";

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

export default function CustomerDetailsPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const { data: visits } = useQuery<Visit[]>({
    queryKey: ["visits"],
    queryFn: () => apiFetch<Visit[]>("/visits"),
  });

  const [visitId, setVisitId] = useState<number>(1);
  const [language, setLanguage] = useState<"English" | "Hindi">("English");
  const [customerMessage, setCustomerMessage] = useState(
    "My washing machine is not draining water. Nearest landmark is Near City Mall, preferred slot 14:00-16:00."
  );
  const [listening, setListening] = useState(false);
  const [result, setResult] = useState<AgentWorkflowResult | null>(null);

  const submitMutation = useMutation({
    mutationFn: (payload: { visit_id: number; customer_message: string; language: string }) =>
      apiFetch<AgentWorkflowResult>(`/visits/${payload.visit_id}/details`, {
        method: "POST",
        body: JSON.stringify({
          customer_message: payload.customer_message,
          language: payload.language,
        }),
      }),
    onSuccess: (res) => {
      setResult(res);
      toast("Structured JSON extracted and saved.", "success");
      queryClient.invalidateQueries();
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  function startSpeech() {
    const SpeechRecognition =
      (window as unknown as Record<string, unknown>).SpeechRecognition ||
      (window as unknown as Record<string, unknown>).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      toast("Web Speech API not supported in this browser; text input works always.", "info");
      return;
    }
    try {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const recog = new (SpeechRecognition as any)();
      recog.lang = language === "Hindi" ? "hi-IN" : "en-IN";
      setListening(true);
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      recog.onresult = (ev: any) => {
        const text = ev.results?.[0]?.[0]?.transcript || "";
        setCustomerMessage(text);
        setListening(false);
      };
      recog.onerror = () => setListening(false);
      recog.onend = () => setListening(false);
      recog.start();
    } catch {
      setListening(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-[#172B4D]">
          Customer Details Collection (English &amp; Hindi)
        </h1>
        <p className="text-sm text-[#64748B]">
          Collect appliance problem, nearest landmark, and preferred time slot, then inspect the Pydantic-validated JSON.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5 space-y-4">
          <div className="p-3.5 rounded-md bg-[#F7F9FC] border border-[#E2E8F0] text-xs space-y-1.5">
            <p className="font-semibold text-[#172B4D]">
              Detail Agent Questions:
            </p>
            <ol className="list-decimal list-inside space-y-1 text-[#475569]">
              <li>What problem are you facing with your appliance?</li>
              <li>What is the nearest address landmark?</li>
              <li>Which time slot do you prefer (10:00-12:00, 12:00-14:00, 14:00-16:00, 16:00-18:00)?</li>
            </ol>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                Visit
              </label>
              <Select
                value={visitId}
                onChange={(e) => setVisitId(Number(e.target.value))}
              >
                {(visits || []).map((v) => (
                  <option key={v.id} value={v.id}>
                    #{v.id} · {v.customer_name} ({v.appliance})
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#172B4D] mb-1">
                Language
              </label>
              <Select
                value={language}
                onChange={(e) => {
                  const lang = e.target.value as "English" | "Hindi";
                  setLanguage(lang);
                  if (lang === "Hindi") {
                    setCustomerMessage(
                      "फ्रिज से ठंडी हवा नहीं आ रही है। लैंडमार्क हनुमान मंदिर के पास है, दोपहर 12:00-14:00 का समय ठीक रहेगा।"
                    );
                  } else {
                    setCustomerMessage(
                      "My washing machine is not draining water. Nearest landmark is Near City Mall, preferred slot 14:00-16:00."
                    );
                  }
                }}
              >
                <option value="English">English</option>
                <option value="Hindi">Hindi</option>
              </Select>
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-semibold text-[#172B4D]">
                Customer Response (Text or Speech-to-Text)
              </label>
              <Button type="button" size="sm" variant="outline" onClick={startSpeech}>
                {listening ? (
                  <>
                    <MicOff className="w-3.5 h-3.5 text-[#B91C1C]" /> Listening...
                  </>
                ) : (
                  <>
                    <Mic className="w-3.5 h-3.5 text-[#2563EB]" /> Speak (Optional)
                  </>
                )}
              </Button>
            </div>
            <Textarea
              rows={4}
              value={customerMessage}
              onChange={(e) => setCustomerMessage(e.target.value)}
            />
          </div>

          <Button
            onClick={() =>
              submitMutation.mutate({
                visit_id: visitId,
                customer_message: customerMessage,
                language,
              })
            }
            disabled={submitMutation.isPending || !customerMessage.trim()}
            className="w-full"
          >
            <Sparkles className="w-4 h-4" />
            {submitMutation.isPending ? "Extracting Details..." : "Extract Structured Details"}
          </Button>
        </Card>

        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-[#172B4D]">
              Original Response &amp; Extracted JSON
            </h2>
            {result && <StatusBadge status={result.decision.decision} />}
          </div>

          {!result ? (
            <div className="p-8 text-center border border-dashed border-[#E2E8F0] rounded-lg text-xs text-[#64748B]">
              Submit an English or Hindi response on the left to view Pydantic JSON extraction.
            </div>
          ) : (
            <div className="space-y-4">
              <div>
                <p className="text-xs font-semibold text-[#172B4D] mb-1">
                  Original Customer Statement
                </p>
                <p className="p-3 rounded-md bg-[#F7F9FC] border border-[#E2E8F0] text-xs text-[#172B4D]">
                  {customerMessage}
                </p>
              </div>
              <div>
                <p className="text-xs font-semibold text-[#172B4D] mb-1">
                  Structured Pydantic JSON
                </p>
                <pre className="p-3.5 rounded-md bg-[#F7F9FC] border border-[#E2E8F0] text-xs text-[#172B4D] overflow-x-auto">
                  {JSON.stringify(result.extracted_details, null, 2)}
                </pre>
              </div>
              <div className="p-3 rounded-md bg-[#EFF6FF] border border-[#BFDBFE] text-xs text-[#172B4D]">
                <strong>Decision:</strong> {result.decision.reason}
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

