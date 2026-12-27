"use client";

import React from "react";
import { X } from "lucide-react";

export function cn(...classes: Array<string | undefined | false | null>) {
  return classes.filter(Boolean).join(" ");
}

export function Card({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "bg-[#FFFFFF] border border-[#E2E8F0] rounded-lg",
        className
      )}
    >
      {children}
    </div>
  );
}

export function Button({
  children,
  variant = "primary",
  size = "md",
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "outline" | "danger" | "ghost";
  size?: "sm" | "md";
}) {
  const variants = {
    primary: "bg-[#2563EB] hover:bg-[#1D4ED8] text-white border border-transparent",
    secondary: "bg-[#EFF6FF] hover:bg-[#DBEAFE] text-[#1D4ED8] border border-[#BFDBFE]",
    outline: "bg-white hover:bg-[#F7F9FC] text-[#172B4D] border border-[#E2E8F0]",
    danger: "bg-[#B91C1C] hover:bg-[#991B1B] text-white border border-transparent",
    ghost: "bg-transparent hover:bg-[#F1F5F9] text-[#475569] border border-transparent",
  };
  const sizes = {
    sm: "px-3 py-1.5 text-xs font-medium",
    md: "px-4 py-2 text-sm font-medium",
  };

  return (
    <button
      {...props}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-md transition-colors disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer",
        variants[variant],
        sizes[size],
        className
      )}
    >
      {children}
    </button>
  );
}

const STATUS_STYLE_MAP: Record<string, string> = {
  confirmed: "bg-[#ECFDF5] text-[#0F766E] border-[#A7F3D0]",
  rescheduled: "bg-[#ECFDF5] text-[#0F766E] border-[#A7F3D0]",
  completed: "bg-[#ECFDF5] text-[#0F766E] border-[#A7F3D0]",
  allocated: "bg-[#ECFDF5] text-[#0F766E] border-[#A7F3D0]",
  resolved: "bg-[#ECFDF5] text-[#0F766E] border-[#A7F3D0]",
  PASS: "bg-[#ECFDF5] text-[#0F766E] border-[#A7F3D0]",
  active: "bg-[#ECFDF5] text-[#0F766E] border-[#A7F3D0]",
  scheduled: "bg-[#EFF6FF] text-[#2563EB] border-[#BFDBFE]",
  waiting: "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]",
  reschedule_requested: "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]",
  no_answer: "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]",
  wrong_key: "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]",
  open: "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]",
  medium: "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]",
  cancelled: "bg-[#F1F5F9] text-[#475569] border-[#CBD5E1]",
  do_not_call: "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]",
  human_handoff: "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]",
  urgent: "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]",
  high: "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]",
  FAIL: "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]",
};

export function StatusBadge({ status, label }: { status: string; label?: string }) {
  const style =
    STATUS_STYLE_MAP[status] || "bg-[#F1F5F9] text-[#475569] border-[#E2E8F0]";
  const text = label || status.replace(/_/g, " ");
  return (
    <span
      className={cn(
        "inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border capitalize whitespace-nowrap",
        style
      )}
    >
      {text}
    </span>
  );
}

export function Input(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      {...props}
      className={cn(
        "w-full rounded-md border border-[#E2E8F0] bg-white px-3 py-2 text-sm text-[#172B4D] placeholder:text-[#94A3B8] focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/15",
        props.className
      )}
    />
  );
}

export function Select(props: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      {...props}
      className={cn(
        "w-full rounded-md border border-[#E2E8F0] bg-white px-3 py-2 text-sm text-[#172B4D] focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/15",
        props.className
      )}
    />
  );
}

export function Textarea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      {...props}
      className={cn(
        "w-full rounded-md border border-[#E2E8F0] bg-white px-3 py-2 text-sm text-[#172B4D] placeholder:text-[#94A3B8] focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/15",
        props.className
      )}
    />
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div className={cn("animate-pulse rounded bg-[#E2E8F0]/70", className)} />
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center py-12 px-4 text-center border border-dashed border-[#E2E8F0] rounded-lg bg-white">
      {icon && <div className="mb-3 text-[#64748B]">{icon}</div>}
      <p className="text-sm font-semibold text-[#172B4D]">{title}</p>
      <p className="mt-1 text-xs text-[#64748B] max-w-md">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function Modal({
  open,
  onClose,
  title,
  children,
  maxWidth = "max-w-2xl",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
  maxWidth?: string;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#172B4D]/40 p-4">
      <div
        className={cn(
          "w-full bg-white border border-[#E2E8F0] rounded-lg overflow-hidden max-h-[90vh] flex flex-col",
          maxWidth
        )}
      >
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-[#E2E8F0]">
          <h3 className="text-base font-semibold text-[#172B4D]">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            className="text-[#64748B] hover:text-[#172B4D] p-1 rounded cursor-pointer"
            aria-label="Close modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-5 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
}

