"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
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
  const [slowLoad, setSlowLoad] = useState(false);

  const { data: user, isLoading, isError } = useQuery<User>({
    queryKey: ["auth-me"],
    queryFn: () => apiFetch<User>("/auth/me", { timeoutMs: 8000 }),
    retry: false,
  });

  useEffect(() => {
    const t = setTimeout(() => setSlowLoad(true), 2500);
    return () => clearTimeout(t);
  }, []);

  useEffect(() => {
    if (isError) {
      router.replace("/login");
    }
  }, [isError, router]);

  if (isLoading || !user) {
    return (
      <div className="min-h-screen bg-[#F7F9FC] flex flex-col items-center justify-center gap-3 p-4 text-center">
        <Logo size="lg" showSubtitle />
        <p className="text-sm text-[#64748B]">
          {slowLoad
            ? "Waking up backend server (free-tier cold start can take a moment)..."
            : "Loading Fixora workspace..."}
        </p>
        {slowLoad && (
          <Link
            href="/login"
            className="text-xs font-medium text-[#2563EB] hover:underline"
          >
            Go to Sign In
          </Link>
        )}
      </div>
    );
  }

  return <AppShell user={user}>{children}</AppShell>;
}
