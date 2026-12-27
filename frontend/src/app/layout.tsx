import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { AppProviders } from "@/components/providers/AppProviders";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
});

export const metadata: Metadata = {
  title: "Fixora — AI-Powered Repair Operations",
  description:
    "Home appliance repair operations platform with LangGraph multi-agent calling, scheduling, and RAG support.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={inter.variable}>
      <body className="min-h-screen bg-[#F7F9FC] text-[#475569]">
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}

