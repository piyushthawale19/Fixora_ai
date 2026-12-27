import React from "react";

interface LogoProps {
  size?: "sm" | "md" | "lg";
  showSubtitle?: boolean;
  className?: string;
}

export function Logo({ size = "md", showSubtitle = false, className = "" }: LogoProps) {
  const iconSize = size === "sm" ? 28 : size === "lg" ? 42 : 34;
  const titleSize =
    size === "sm" ? "text-base" : size === "lg" ? "text-2xl" : "text-lg";

  return (
    <div className={`inline-flex items-center gap-2.5 select-none ${className}`}>
      <svg
        width={iconSize}
        height={iconSize}
        viewBox="0 0 36 36"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="shrink-0"
      >
        <rect width="36" height="36" rx="8" fill="#2563EB" />
        <path
          d="M9 17.5L18 9.5L27 17.5V26.5C27 27.0523 26.5523 27.5 26 27.5H10C9.44772 27.5 9 27.0523 9 26.5V17.5Z"
          stroke="#FFFFFF"
          strokeWidth="2"
          strokeLinejoin="round"
        />
        <path
          d="M15.5 21.5L17.5 23.5L21.5 18.5"
          stroke="#FFFFFF"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <div className="flex flex-col leading-tight">
        <span className={`${titleSize} font-bold tracking-tight text-[#172B4D]`}>
          Fixora
        </span>
        {showSubtitle && (
          <span className="text-[11px] font-medium text-[#64748B] tracking-wide uppercase">
            Repair Operations
          </span>
        )}
      </div>
    </div>
  );
}

