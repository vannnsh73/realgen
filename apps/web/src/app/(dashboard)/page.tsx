"use client";

import Link from "next/link";
import { useAuth } from "@/hooks/use-auth";
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";

type TodayMetrics = { new_leads: number; unanswered_leads: number; visits_today: number; overdue_tasks: number };

export default function DashboardPage() {
  const { user, workspace } = useAuth();
  const { data: today, isLoading: isLoadingToday } = useQuery<TodayMetrics>({ queryKey: ["dashboard", "today"], queryFn: () => apiClient("/dashboard/today") });

  return (
    <div className="flex flex-col w-full gap-space-lg">
      {/* Top Hero & Greeting */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-space-md">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-space-sm">
            <h1 className="font-headline text-2xl font-bold tracking-tight text-on-surface">
              Suprabhat, {user?.name || "Broker"}!
            </h1>
            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-surface-container-high text-primary-container text-xs font-semibold">
              <span className="material-symbols-outlined text-[14px]">
                wb_sunny
              </span>{" "}
              {workspace?.settings?.city || "Jaipur"}
            </span>
          </div>
          <p className="text-sm text-on-surface-variant">
            Welcome to RealGen — your automation-first CRM.
          </p>
        </div>

        {/* Quick Action Tools */}
        <div className="flex items-center flex-wrap gap-2.5">
          <Link
            href="/team"
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-primary-container text-on-primary shadow-sm hover:bg-primary transition-all text-sm font-semibold cursor-pointer"
          >
            <span className="material-symbols-outlined text-[18px]">
              person_add
            </span>
            <span>+ Invite Team Agent</span>
          </Link>
        </div>
      </div>

      {/* AI Intelligence Briefing Banner */}
      <div className="relative overflow-hidden rounded-xl bg-gradient-to-r from-secondary-fixed/40 via-surface-container-lowest to-surface-container-low p-space-md shadow-sm border border-outline-variant/30">
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-space-md">
          <div className="flex items-start gap-space-md flex-1">
            <div className="w-10 h-10 rounded-xl bg-secondary-container/30 text-secondary flex items-center justify-center shrink-0 mt-0.5">
              <span className="material-symbols-outlined text-[24px]">
                smart_toy
              </span>
            </div>
            <div className="flex flex-col gap-1">
              <div className="flex items-center gap-2">
                <span className="text-xs text-on-surface uppercase tracking-wider font-bold">
                  AI Real Estate Engine
                </span>
                <span className="px-2 py-0.5 rounded-full bg-secondary-container text-on-secondary-fixed text-[10px] font-bold">
                  Phase 1 Active
                </span>
              </div>
              <p className="text-sm text-on-surface">Your lead pipeline, property matches and follow-ups at a glance.</p>
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-space-md sm:grid-cols-2 xl:grid-cols-4">
        {[["New leads", today?.new_leads], ["Unanswered", today?.unanswered_leads], ["Visits today", today?.visits_today], ["Overdue tasks", today?.overdue_tasks]].map(([label, value]) => (
          <div key={String(label)} className="rounded-xl border border-outline-variant/30 bg-surface-container-lowest p-space-md shadow-sm"><p className="text-xs font-semibold uppercase tracking-wider text-outline">{label}</p><p className="mt-3 font-headline text-2xl font-bold text-on-surface">{isLoadingToday ? "…" : value ?? 0}</p></div>
        ))}
      </div>

      {/* Workspace context cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-space-md">
        <div className="p-space-md rounded-xl bg-surface-container-lowest border border-outline-variant/30 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-outline font-semibold">
              Current Agency
            </span>
            <div className="w-8 h-8 rounded-lg bg-surface-container-low flex items-center justify-center text-primary-container">
              <span className="material-symbols-outlined text-[20px]">
                apartment
              </span>
            </div>
          </div>
          <div className="my-2">
            <span className="font-headline text-xl font-bold text-on-surface">
              {workspace?.name}
            </span>
          </div>
          <div className="text-xs text-on-surface-variant">
            Plan: <span className="font-semibold capitalize">{workspace?.plan}</span>
          </div>
        </div>

        <div className="p-space-md rounded-xl bg-surface-container-lowest border border-outline-variant/30 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-outline font-semibold">
              Your Role
            </span>
            <div className="w-8 h-8 rounded-lg bg-surface-container-low flex items-center justify-center text-secondary">
              <span className="material-symbols-outlined text-[20px]">
                badge
              </span>
            </div>
          </div>
          <div className="my-2">
            <span className="font-headline text-xl font-bold text-secondary">
              {user?.role}
            </span>
          </div>
          <div className="text-xs text-on-surface-variant">
            {user?.role === "Owner" ? "Full access & team management" : "Assigned leads access"}
          </div>
        </div>

        <div className="p-space-md rounded-xl bg-surface-container-lowest border border-outline-variant/30 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase tracking-wider text-outline font-semibold">
              Next Milestone
            </span>
            <div className="w-8 h-8 rounded-lg bg-surface-container-low flex items-center justify-center text-primary-container">
              <span className="material-symbols-outlined text-[20px]">
                filter_alt
              </span>
            </div>
          </div>
          <div className="my-2">
            <span className="font-headline text-xl font-bold text-on-surface">
              Phase 2 Leads
            </span>
          </div>
          <div className="text-xs text-on-surface-variant">
            Webhooks, CSV Import, Round-robin
          </div>
        </div>
      </div>
    </div>
  );
}
