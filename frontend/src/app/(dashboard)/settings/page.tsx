"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LogOut, Save, ShieldCheck } from "lucide-react";

import { useToast } from "@/components/providers/AppProviders";
import {
  Button,
  Card,
  Input,
  Select,
  Skeleton,
  StatusBadge,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { AppSettings } from "@/lib/types";

export default function SettingsPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const { data: settings, isLoading } = useQuery<AppSettings>({
    queryKey: ["settings"],
    queryFn: () => apiFetch<AppSettings>("/settings"),
  });

  const [businessName, setBusinessName] = useState("");
  const [operatingHours, setOperatingHours] = useState("");
  const [defaultLanguage, setDefaultLanguage] = useState("English");
  const [notificationsEnabled, setNotificationsEnabled] = useState(true);

  useEffect(() => {
    if (settings) {
      setBusinessName(settings.business_name);
      setOperatingHours(settings.operating_hours);
      setDefaultLanguage(settings.default_language);
      setNotificationsEnabled(settings.notifications_enabled);
    }
  }, [settings]);

  const updateMutation = useMutation({
    mutationFn: () =>
      apiFetch<AppSettings>("/settings", {
        method: "PATCH",
        body: JSON.stringify({
          business_name: businessName,
          operating_hours: operatingHours,
          default_language: defaultLanguage,
          notifications_enabled: notificationsEnabled,
        }),
      }),
    onSuccess: () => {
      toast("Settings updated successfully.", "success");
      queryClient.invalidateQueries({ queryKey: ["settings"] });
    },
    onError: (err: Error) => toast(err.message, "error"),
  });

  async function handleLogout() {
    await apiFetch("/auth/logout", { method: "POST" });
    router.replace("/login");
  }

  if (isLoading || !settings) {
    return <Skeleton className="h-80" />;
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-xl font-bold text-[#172B4D]">
          Platform Settings &amp; Configuration
        </h1>
        <p className="text-sm text-[#64748B]">
          Manage business operations, notification preferences, and inspect runtime AI/database status.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold text-[#172B4D]">
            Business &amp; Language Settings
          </h2>
          <div>
            <label className="block text-xs font-semibold text-[#172B4D] mb-1">
              Business Name
            </label>
            <Input
              value={businessName}
              onChange={(e) => setBusinessName(e.target.value)}
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#172B4D] mb-1">
              Business Operating Hours
            </label>
            <Input
              value={operatingHours}
              onChange={(e) => setOperatingHours(e.target.value)}
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#172B4D] mb-1">
              Default Agent Language
            </label>
            <Select
              value={defaultLanguage}
              onChange={(e) => setDefaultLanguage(e.target.value)}
            >
              <option value="English">English</option>
              <option value="Hindi">Hindi</option>
            </Select>
          </div>
          <label className="flex items-center gap-2 text-xs text-[#172B4D] cursor-pointer">
            <input
              type="checkbox"
              checked={notificationsEnabled}
              onChange={(e) => setNotificationsEnabled(e.target.checked)}
              className="rounded border-[#E2E8F0]"
            />
            Enable urgent safety &amp; human handoff notifications
          </label>
          <Button
            onClick={() => updateMutation.mutate()}
            disabled={updateMutation.isPending}
          >
            <Save className="w-4 h-4" />
            {updateMutation.isPending ? "Saving..." : "Save Settings"}
          </Button>
        </Card>

        <div className="space-y-6">
          <Card className="p-5 space-y-3">
            <h2 className="text-base font-semibold text-[#172B4D]">
              Administrator Profile
            </h2>
            <div className="text-xs space-y-1.5">
              <p>
                <span className="text-[#64748B]">Name:</span>{" "}
                <strong className="text-[#172B4D]">{settings.admin_name}</strong>
              </p>
              <p>
                <span className="text-[#64748B]">Email:</span>{" "}
                <strong className="text-[#172B4D]">{settings.admin_email}</strong>
              </p>
              <p>
                <span className="text-[#64748B]">Business Timezone:</span>{" "}
                <strong className="text-[#172B4D]">{settings.timezone}</strong>
              </p>
              <p>
                <span className="text-[#64748B]">Active Service Date:</span>{" "}
                <strong className="text-[#172B4D]">{settings.service_date}</strong>
              </p>
            </div>
            <div className="pt-2">
              <Button variant="danger" size="sm" onClick={handleLogout}>
                <LogOut className="w-3.5 h-3.5" />
                Sign Out
              </Button>
            </div>
          </Card>

          <Card className="p-5 space-y-3">
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-[#2563EB]" />
              <h2 className="text-base font-semibold text-[#172B4D]">
                AI Provider &amp; Telemetry Status
              </h2>
            </div>
            <div className="text-xs space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[#64748B]">LLM Provider</span>
                <StatusBadge status="active" label={settings.llm_mode_description} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[#64748B]">LangSmith Tracing</span>
                <StatusBadge
                  status={settings.langsmith_enabled ? "confirmed" : "waiting"}
                  label={
                    settings.langsmith_enabled
                      ? `Enabled (${settings.langsmith_project})`
                      : "Disabled (No Key)"
                  }
                />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[#64748B]">MongoDB Store</span>
                <StatusBadge status="scheduled" label={settings.mongo_mode} />
              </div>
              <p className="text-[11px] text-[#64748B] pt-1">
                API keys and secrets are read strictly from server environment variables and are never exposed to the browser.
              </p>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

