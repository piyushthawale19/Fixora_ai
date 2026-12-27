"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BookOpen,
  CalendarDays,
  ChevronRight,
  ClipboardList,
  GitBranch,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  PhoneCall,
  PhoneForwarded,
  Settings,
  Users,
  X,
} from "lucide-react";

import { Logo } from "@/components/brand/Logo";
import { useToast } from "@/components/providers/AppProviders";
import { apiFetch } from "@/lib/api";
import { User } from "@/lib/types";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/campaign", label: "Call Campaign", icon: PhoneForwarded },
  { href: "/simulator", label: "Call Simulator", icon: PhoneCall },
  { href: "/details", label: "Customer Details", icon: ClipboardList },
  { href: "/schedule", label: "Technician Schedule", icon: CalendarDays },
  { href: "/waiting-list", label: "Waiting List", icon: Users },
  { href: "/call-logs", label: "Call Logs", icon: History },
  { href: "/agents", label: "AI Agent Monitoring", icon: Activity },
  { href: "/dashboard/observability/langsmith", label: "LangSmith Trace Center", icon: GitBranch },
  { href: "/knowledge-base", label: "Knowledge Base", icon: BookOpen },
  { href: "/integration", label: "Integration Design", icon: GitBranch },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({
  user,
  children,
}: {
  user: User;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { toast } = useToast();
  const [mobileOpen, setMobileOpen] = useState(false);

  const activeItem =
    NAV_ITEMS.find((item) =>
      item.href === "/" ? pathname === "/" : pathname.startsWith(item.href)
    ) || NAV_ITEMS[0];

  async function handleLogout() {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
      toast("Signed out safely", "info");
      router.replace("/login");
    } catch {
      router.replace("/login");
    }
  }

  const sidebarBody = (
    <div className="flex flex-col h-full bg-white border-r border-[#E2E8F0]">
      <div className="px-5 py-4 border-b border-[#E2E8F0] flex items-center justify-between">
        <Link href="/" onClick={() => setMobileOpen(false)}>
          <Logo size="md" showSubtitle />
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="lg:hidden text-[#64748B] hover:text-[#172B4D]"
          aria-label="Close sidebar"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive =
            item.href === "/"
              ? pathname === "/"
              : pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors ${isActive
                  ? "bg-[#EFF6FF] text-[#2563EB] border border-[#BFDBFE]"
                  : "text-[#475569] hover:bg-[#F7F9FC] hover:text-[#172B4D] border border-transparent"
                }`}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="p-4 border-t border-[#E2E8F0] bg-[#F7F9FC]/60">
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="text-xs font-semibold text-[#172B4D] truncate">
              {user.full_name}
            </p>
            <p className="text-[11px] text-[#64748B] truncate">{user.email}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title="Sign out"
            className="p-2 rounded-md text-[#64748B] hover:text-[#B91C1C] hover:bg-[#FEF2F2] transition-colors cursor-pointer"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#F7F9FC]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">
        {sidebarBody}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-[#172B4D]/40"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative w-64 max-w-[80vw] h-full z-10">
            {sidebarBody}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-30 h-14 bg-white border-b border-[#E2E8F0] px-4 lg:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded-md border border-[#E2E8F0] text-[#475569]"
              aria-label="Open menu"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="flex items-center gap-1.5 text-xs text-[#64748B] truncate">
              <span className="font-medium text-[#172B4D]">Fixora</span>
              <ChevronRight className="w-3.5 h-3.5" />
              <span className="text-[#475569] font-medium truncate">
                {activeItem.label}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden sm:inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium bg-[#EFF6FF] text-[#2563EB] border border-[#BFDBFE]">
              Simulated Demo Mode · Asia/Kolkata
            </span>
            <Link
              href="/simulator"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-[#2563EB] text-white hover:bg-[#1D4ED8] transition-colors"
            >
              <PhoneCall className="w-3.5 h-3.5" />
              <span>Simulator</span>
            </Link>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}

