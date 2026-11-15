"use client";

import Link from "next/link";
import { useState } from "react";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { AddLeadModal } from "@/components/leads/add-lead-modal";
import { CSVImportModal } from "@/components/leads/csv-import-modal";
import { KanbanBoard } from "@/components/leads/kanban-board";
import { WebhookModal } from "@/components/leads/webhook-modal";
import { LeadStatus, useLeads, useLeadStats } from "@/hooks/use-leads";
import { formatINR, formatRelativeTime } from "@/lib/formatters";

const JAIPUR_LOCALITIES = [
  "All Jaipur",
  "Vaishali Nagar",
  "Mansarovar",
  "Jagatpura",
  "Malviya Nagar",
  "C-Scheme",
  "Ajmer Road",
  "Tonk Road",
  "Bani Park",
];

const SOURCES = [
  "All Sources",
  "Direct Call",
  "WhatsApp Direct",
  "Meta Ads",
  "99acres",
  "MagicBricks",
  "Website Form",
  "webhook",
  "csv_import",
];

export function LeadsTable({ leads }: { leads: any[] }) {
  return (
    <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-xl shadow-sm overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-outline-variant/20 text-xs uppercase tracking-wider text-outline bg-surface-container-low/50">
              <th className="px-6 py-3">Lead Name</th>
              <th className="px-6 py-3">Phone</th>
              <th className="px-6 py-3">Stage</th>
              <th className="px-6 py-3">Score</th>
              <th className="px-6 py-3">Locality &amp; BHK</th>
              <th className="px-6 py-3">Budget</th>
              <th className="px-6 py-3">Assigned To</th>
              <th className="px-6 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-outline-variant/10 text-sm">
            {leads.map((lead) => (
              <tr
                key={lead.id}
                className="hover:bg-surface-container-low/30 transition-colors"
              >
                <td className="px-6 py-4 font-semibold text-on-surface">
                  <Link
                    href={`/leads/${lead.id}`}
                    className="hover:text-primary transition-colors"
                  >
                    {lead.name}
                  </Link>
                </td>
                <td className="px-6 py-4 text-xs font-mono text-on-surface-variant">
                  {lead.phone}
                </td>
                <td className="px-6 py-4">
                  <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-surface-container-high text-on-surface">
                    {lead.status}
                  </span>
                </td>
                <td className="px-6 py-4">
                  <span
                    className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-bold ${
                      lead.score === "hot"
                        ? "bg-secondary-fixed text-on-secondary-fixed"
                        : lead.score === "warm"
                        ? "bg-surface-container-highest text-primary"
                        : "bg-surface-container-low text-outline"
                    }`}
                  >
                    {lead.score === "hot" ? "🔥 Hot" : lead.score}
                  </span>
                </td>
                <td className="px-6 py-4 text-xs text-on-surface-variant">
                  {lead.qualification.locality || "Jaipur"}
                  {lead.qualification.bhk ? ` (${lead.qualification.bhk} BHK)` : ""}
                </td>
                <td className="px-6 py-4 font-headline text-xs font-bold text-primary">
                  {formatINR(
                    lead.qualification.budget_max || lead.qualification.budget_min
                  )}
                </td>
                <td className="px-6 py-4 text-xs text-on-surface-variant">
                  {lead.assigned_user_name || "Unassigned"}
                </td>
                <td className="px-6 py-4 text-right">
                  <Link
                    href={`/leads/${lead.id}`}
                    className="inline-flex items-center gap-1 text-xs text-primary font-semibold hover:underline"
                  >
                    <span>View Detail</span>
                    <span className="material-symbols-outlined text-[14px]">
                      arrow_forward
                    </span>
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function LeadsPage() {
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [localityFilter, setLocalityFilter] = useState<string>("All Jaipur");
  const [sourceFilter, setSourceFilter] = useState<string>("All Sources");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [viewMode, setViewMode] = useState<"kanban" | "table">("kanban");

  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [isCSVModalOpen, setIsCSVModalOpen] = useState(false);
  const [isWebhookModalOpen, setIsWebhookModalOpen] = useState(false);
  const [activeStageForAdd, setActiveStageForAdd] = useState<LeadStatus>("New");

  const filters = {
    status: statusFilter || undefined,
    locality: localityFilter !== "All Jaipur" ? localityFilter : undefined,
    source: sourceFilter !== "All Sources" ? sourceFilter : undefined,
    search: searchQuery || undefined,
  };

  const { data: leads = [], isLoading, error, refetch } = useLeads(filters);
  const { data: stats } = useLeadStats();

  const handleQuickAdd = (stage: LeadStatus) => {
    setActiveStageForAdd(stage);
    setIsAddModalOpen(true);
  };

  if (error) {
    return <ErrorState message={error.message} onRetry={() => refetch()} />;
  }

  const totalPipeline = stats?.total_pipeline_value || 0;
  const totalCount = stats?.total_leads || leads.length;

  return (
    <div className="flex flex-col w-full gap-space-lg">
      {/* Top Visual Banner matching Stitch Leads Pipeline */}
      <div className="relative overflow-hidden rounded-xl bg-surface-container-lowest border border-outline-variant/30 p-space-lg shadow-sm">
        <div className="absolute -right-20 -top-20 w-80 h-80 rounded-full bg-gradient-to-br from-primary-fixed/30 via-secondary-fixed/20 to-transparent blur-3xl pointer-events-none" />
        <div className="relative flex flex-col lg:flex-row lg:items-center justify-between gap-space-md">
          <div className="flex flex-col gap-1">
            <div className="flex items-center gap-space-sm flex-wrap">
              <span className="text-xs uppercase tracking-wider px-2 py-0.5 rounded-full bg-primary/10 text-primary font-bold">
                Jaipur Market Live
              </span>
              <span className="inline-flex items-center gap-1.5 text-xs text-secondary font-semibold bg-secondary-fixed/50 px-2.5 py-0.5 rounded-full">
                <span className="w-1.5 h-1.5 rounded-full bg-secondary animate-ping" />
                Auto-assignment: Active
              </span>
              <span className="text-xs text-on-surface-variant font-medium">
                E.164 Normalization &amp; Deduplication
              </span>
            </div>

            <div className="flex items-baseline gap-space-md flex-wrap mt-1">
              <h1 className="font-headline text-2xl font-bold tracking-tight text-on-surface">
                Leads Pipeline
              </h1>
              <div className="flex items-center gap-2">
                <span className="px-2.5 py-1 rounded-lg bg-surface-container-high text-on-surface text-xs font-semibold">
                  {totalCount} Active Leads
                </span>
                <span className="text-outline-variant">•</span>
                <span className="font-headline text-xl text-primary font-bold">
                  {formatINR(totalPipeline)}
                </span>
                <span className="text-xs text-on-surface-variant uppercase tracking-wider font-semibold">
                  Total Valuation
                </span>
              </div>
            </div>
          </div>

          {/* Action Group */}
          <div className="flex items-center gap-2.5 flex-wrap self-start lg:self-auto">
            <button
              onClick={() => setIsCSVModalOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-2 bg-surface-container-low hover:bg-surface-container text-on-surface text-xs font-semibold rounded-xl transition-all shadow-sm cursor-pointer"
            >
              <span className="material-symbols-outlined text-[18px]">
                file_upload
              </span>
              <span>Import CSV</span>
            </button>

            <button
              onClick={() => setIsWebhookModalOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-2 bg-surface-container-low hover:bg-surface-container text-on-surface text-xs font-semibold rounded-xl transition-all shadow-sm cursor-pointer"
            >
              <span className="material-symbols-outlined text-[18px]">
                webhook
              </span>
              <span>Webhooks &amp; Forms</span>
            </button>

            <button
              onClick={() => handleQuickAdd("New")}
              className="inline-flex items-center gap-1.5 px-4 py-2 bg-primary-container text-on-primary hover:bg-primary text-xs font-semibold rounded-xl shadow-md transition-all cursor-pointer"
            >
              <span className="material-symbols-outlined text-[18px]">
                person_add
              </span>
              <span>+ Add Lead</span>
            </button>
          </div>
        </div>

        {/* AI Insight Ribbon */}
        <div className="mt-space-md p-space-md rounded-xl bg-gradient-to-r from-surface-container-high/60 via-surface-container-low to-surface-container-highest/40 flex flex-col md:flex-row md:items-center justify-between gap-space-sm border border-outline-variant/20 shadow-sm">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-secondary-container text-on-secondary-fixed flex items-center justify-center shrink-0">
              <span className="material-symbols-outlined text-[18px]">
                auto_awesome
              </span>
            </div>
            <div className="flex flex-col">
              <span className="text-xs font-semibold text-on-surface">
                Rule-Based Qualification Engine (FR-13 Active)
              </span>
              <span className="text-[11px] text-on-surface-variant">
                Leads are automatically triaged into Hot, Warm, and Cold based on declared budget, locality, and timeline constraints.
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Interactive Controls Bar: Filters & View Switcher */}
      <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-xl p-space-md shadow-sm flex flex-col lg:flex-row items-stretch lg:items-center justify-between gap-space-md">
        {/* Search & Filter Dropdowns */}
        <div className="flex items-center flex-1 gap-2.5 flex-wrap">
          <div className="relative min-w-[240px] flex-1">
            <span className="material-symbols-outlined absolute left-3 top-2.5 text-outline text-[18px]">
              search
            </span>
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by name, phone, locality, tags..."
              className="w-full pl-9 pr-3 py-2 bg-surface-container-low text-on-surface placeholder:text-outline text-xs rounded-xl outline-none focus:ring-1 focus:ring-primary-container transition-all"
            />
          </div>

          {/* Locality Dropdown */}
          <select
            value={localityFilter}
            onChange={(e) => setLocalityFilter(e.target.value)}
            className="px-3 py-2 bg-surface-container-low text-on-surface text-xs font-semibold rounded-xl outline-none border border-outline-variant/30 cursor-pointer"
          >
            {JAIPUR_LOCALITIES.map((loc) => (
              <option key={loc} value={loc}>
                Locality: {loc}
              </option>
            ))}
          </select>

          {/* Source Dropdown */}
          <select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="px-3 py-2 bg-surface-container-low text-on-surface text-xs font-semibold rounded-xl outline-none border border-outline-variant/30 cursor-pointer"
          >
            {SOURCES.map((s) => (
              <option key={s} value={s}>
                Source: {s}
              </option>
            ))}
          </select>
        </div>

        {/* View Switcher: Kanban vs Table */}
        <div className="flex items-center gap-1 p-1 rounded-xl bg-surface-container-low shrink-0 self-start lg:self-auto">
          <button
            onClick={() => setViewMode("kanban")}
            className={`flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-bold transition-all cursor-pointer ${
              viewMode === "kanban"
                ? "bg-surface-container-lowest text-primary shadow-sm"
                : "text-on-surface-variant hover:text-on-surface"
            }`}
          >
            <span className="material-symbols-outlined text-[16px]">
              view_kanban
            </span>
            <span>Kanban</span>
          </button>
          <button
            onClick={() => setViewMode("table")}
            className={`flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-bold transition-all cursor-pointer ${
              viewMode === "table"
                ? "bg-surface-container-lowest text-primary shadow-sm"
                : "text-on-surface-variant hover:text-on-surface"
            }`}
          >
            <span className="material-symbols-outlined text-[16px]">
              table_rows
            </span>
            <span>Table View</span>
          </button>
        </div>
      </div>

      {/* Main Board / Table Area */}
      {isLoading ? (
        <LoadingSkeleton rows={5} />
      ) : leads.length === 0 ? (
        <EmptyState
          icon="filter_alt"
          title="No leads match your filter"
          description="Try broadening your search query or add a new inbound lead."
          action={
            <button
              onClick={() => handleQuickAdd("New")}
              className="px-4 py-2 bg-primary-container text-on-primary text-xs font-semibold rounded-xl shadow-sm hover:bg-primary transition-all cursor-pointer"
            >
              + Create Inbound Lead
            </button>
          }
        />
      ) : viewMode === "kanban" ? (
        <KanbanBoard leads={leads} onQuickAdd={handleQuickAdd} />
      ) : (
        <LeadsTable leads={leads} />
      )}

      {/* Modals */}
      <AddLeadModal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        defaultStage={activeStageForAdd}
      />
      <CSVImportModal
        isOpen={isCSVModalOpen}
        onClose={() => setIsCSVModalOpen(false)}
      />
      <WebhookModal
        isOpen={isWebhookModalOpen}
        onClose={() => setIsWebhookModalOpen(false)}
      />
    </div>
  );
}
