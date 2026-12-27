"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Edit3, Plus, Search } from "lucide-react";

import { useToast } from "@/components/providers/AppProviders";
import {
  Button,
  Card,
  Input,
  Modal,
  Select,
  Skeleton,
  StatusBadge,
  Textarea,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { KnowledgeDoc, RagQueryResult } from "@/lib/types";

export default function KnowledgeBasePage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const [question, setQuestion] = useState("How much will the repair cost?");
  const [ragResult, setRagResult] = useState<RagQueryResult | null>(null);
  const [editingDoc, setEditingDoc] = useState<KnowledgeDoc | null>(null);
  const [creating, setCreating] = useState(false);

  const [formTitle, setFormTitle] = useState("");
  const [formCategory, setFormCategory] = useState<"faq" | "price_list">("faq");
  const [formContent, setFormContent] = useState("");

  const { data: docs, isLoading } = useQuery<KnowledgeDoc[]>({
    queryKey: ["knowledge-base"],
    queryFn: () => apiFetch<KnowledgeDoc[]>("/knowledge-base"),
  });

  const queryMutation = useMutation({
    mutationFn: (q: string) =>
      apiFetch<RagQueryResult>("/knowledge-base/query", {
        method: "POST",
        body: JSON.stringify({ question: q }),
      }),
    onSuccess: (res) => setRagResult(res),
    onError: (err: Error) => toast(err.message, "error"),
  });

  const saveMutation = useMutation({
    mutationFn: (payload: {
      id?: number;
      title: string;
      category: "faq" | "price_list";
      content: string;
    }) => {
      if (payload.id) {
        return apiFetch<KnowledgeDoc>(`/knowledge-base/${payload.id}`, {
          method: "PATCH",
          body: JSON.stringify({
            title: payload.title,
            category: payload.category,
            content: payload.content,
          }),
        });
      }
      return apiFetch<KnowledgeDoc>("/knowledge-base", {
        method: "POST",
        body: JSON.stringify({
          title: payload.title,
          category: payload.category,
          content: payload.content,
          is_demo_only: true,
        }),
      });
    },
    onSuccess: () => {
      toast("Knowledge base document saved.", "success");
      setCreating(false);
      setEditingDoc(null);
      queryClient.invalidateQueries({ queryKey: ["knowledge-base"] });
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  function openCreate() {
    setFormTitle("");
    setFormCategory("faq");
    setFormContent("");
    setCreating(true);
  }

  function openEdit(doc: KnowledgeDoc) {
    setFormTitle(doc.title);
    setFormCategory(doc.category);
    setFormContent(doc.content);
    setEditingDoc(doc);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#172B4D]">
            FAQ &amp; Demo Price-List Knowledge Base (RAG)
          </h1>
          <p className="text-sm text-[#64748B]">
            All prices are demo-only sample data. LangChain retrieves grounded answers and escalates unknown repair estimates to humans.
          </p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="w-4 h-4" />
          Add Document
        </Button>
      </div>

      {/* Live RAG Retrieval Tester */}
      <Card className="p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-[#172B4D]">
            Test LangChain RAG Retrieval &amp; No-Answer Escalation
          </h2>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                const q = "What are your business operating hours?";
                setQuestion(q);
                queryMutation.mutate(q);
              }}
            >
              Ask Hours (Answered)
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                const q = "How much will the repair cost?";
                setQuestion(q);
                queryMutation.mutate(q);
              }}
            >
              Ask Exact Cost (Escalated)
            </Button>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-2">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-[#64748B] absolute left-3 top-2.5" />
            <Input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a customer question..."
              className="pl-9"
            />
          </div>
          <Button
            onClick={() => queryMutation.mutate(question)}
            disabled={queryMutation.isPending || !question.trim()}
          >
            {queryMutation.isPending ? "Retrieving..." : "Query RAG"}
          </Button>
        </div>

        {ragResult && (
          <div
            className={`p-4 rounded-md border text-xs space-y-2 ${ragResult.escalate_to_human
                ? "border-[#FDE68A] bg-[#FFFBEB]"
                : "border-[#A7F3D0] bg-[#ECFDF5]"
              }`}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <StatusBadge
                  status={ragResult.answered ? "confirmed" : "human_handoff"}
                  label={
                    ragResult.answered
                      ? "Answered from Knowledge Base"
                      : "Escalated to Human Coordinator"
                  }
                />
                <span className="text-[#64748B]">
                  Confidence: {ragResult.confidence}
                </span>
              </div>
            </div>
            <p className="text-sm text-[#172B4D]">{ragResult.answer}</p>
            {ragResult.escalation_reason && (
              <p className="text-[#B45309]">
                <strong>Escalation Reason:</strong> {ragResult.escalation_reason}
              </p>
            )}
            {ragResult.sources.length > 0 && (
              <div className="pt-2 border-t border-[#E2E8F0]">
                <p className="font-semibold text-[#172B4D] mb-1">
                  Retrieved Chunks:
                </p>
                <div className="space-y-1">
                  {ragResult.sources.map((src, i) => (
                    <div key={i} className="text-[11px] text-[#475569]">
                      • <strong>{src.title}</strong> (score {src.score})
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Card>

      {/* Documents List */}
      {isLoading ? (
        <Skeleton className="h-72" />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {(docs || []).map((doc) => (
            <Card key={doc.id} className="p-4 flex flex-col justify-between gap-3">
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <BookOpen className="w-4 h-4 text-[#2563EB] shrink-0" />
                    <h3 className="text-sm font-semibold text-[#172B4D]">
                      {doc.title}
                    </h3>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <StatusBadge
                      status={doc.category === "price_list" ? "waiting" : "scheduled"}
                      label={doc.category === "price_list" ? "Price List" : "FAQ"}
                    />
                    {doc.is_demo_only && (
                      <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-[#F1F5F9] text-[#475569] border border-[#E2E8F0]">
                        Demo Only
                      </span>
                    )}
                  </div>
                </div>
                <p className="text-xs text-[#475569] leading-relaxed">
                  {doc.content}
                </p>
              </div>
              <div className="flex justify-end pt-2 border-t border-[#E2E8F0]">
                <Button size="sm" variant="outline" onClick={() => openEdit(doc)}>
                  <Edit3 className="w-3.5 h-3.5" />
                  Edit
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={creating || Boolean(editingDoc)}
        onClose={() => {
          setCreating(false);
          setEditingDoc(null);
        }}
        title={editingDoc ? `Edit: ${editingDoc.title}` : "Add Knowledge Document"}
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[#172B4D] mb-1">
              Title
            </label>
            <Input
              value={formTitle}
              onChange={(e) => setFormTitle(e.target.value)}
              placeholder="e.g. Microwave Inspection Charge"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#172B4D] mb-1">
              Category
            </label>
            <Select
              value={formCategory}
              onChange={(e) =>
                setFormCategory(e.target.value as "faq" | "price_list")
              }
            >
              <option value="faq">Business FAQ</option>
              <option value="price_list">Demo Price List</option>
            </Select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#172B4D] mb-1">
              Content
            </label>
            <Textarea
              rows={4}
              value={formContent}
              onChange={(e) => setFormContent(e.target.value)}
              placeholder="Enter verified policy or demo-only starting rate..."
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button
              variant="outline"
              onClick={() => {
                setCreating(false);
                setEditingDoc(null);
              }}
            >
              Cancel
            </Button>
            <Button
              disabled={
                formTitle.trim().length < 3 ||
                formContent.trim().length < 5 ||
                saveMutation.isPending
              }
              onClick={() =>
                saveMutation.mutate({
                  id: editingDoc?.id,
                  title: formTitle,
                  category: formCategory,
                  content: formContent,
                })
              }
            >
              {saveMutation.isPending ? "Saving..." : "Save Document"}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

