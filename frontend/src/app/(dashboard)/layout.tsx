"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";

import { Logo } from "@/components/brand/Logo";
import { AppShell } from "@/components/layout/AppShell";
import { apiFetch } from "@/lib/api";
import { User } from "@/lib/types";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const { data: user, isLoading, isError } = useQuery<User>({
    queryKey: ["auth-me"],
    queryFn: () => apiFetch<User>("/auth/me"),
    retry: false,
  });

  useEffect(() => {
    if (isError) {
      router.replace("/login");
    }
  }, [isError, router]);

  if (isLoading || !user) {
    return (
      <div className="min-h-screen bg-[#F7F9FC] flex flex-col items-center justify-center gap-4">
        <Logo size="lg" showSubtitle />
        <p className="text-sm text-[#64748B]">Loading Fixora workspace...</p>
      </div>
    );
  }

  return <AppShell user={user}>{children}</AppShell>;
}

