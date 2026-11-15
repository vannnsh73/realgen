"use client";

import { useDroppable } from "@dnd-kit/core";
import { Lead, LeadStatus } from "@/hooks/use-leads";
import { formatINR } from "@/lib/formatters";
import { LeadCard } from "./lead-card";

interface KanbanColumnProps {
  stage: LeadStatus;
  leads: Lead[];
  onQuickAdd?: (stage: LeadStatus) => void;
}

const STAGE_DOT_COLORS: Record<LeadStatus, string> = {
  New: "bg-[#2563eb]",
  Contacted: "bg-primary",
  Qualified: "bg-primary-container",
  "Site Visit": "bg-secondary-container",
  Negotiation: "bg-tertiary",
  Won: "bg-emerald-600",
  Lost: "bg-rose-500",
};

export function KanbanColumn({ stage, leads, onQuickAdd }: KanbanColumnProps) {
  const { setNodeRef, isOver } = useDroppable({
    id: stage,
    data: { stage },
  });

  const totalValue = leads.reduce(
    (acc, lead) =>
      acc + (lead.qualification.budget_max || lead.qualification.budget_min || 0),
    0
  );

  return (
    <div
      ref={setNodeRef}
      className={`flex flex-col gap-space-sm bg-surface-container-low/60 rounded-xl p-3 min-h-[580px] transition-colors border ${
        isOver
          ? "border-primary-container bg-surface-container-high/70 ring-2 ring-primary/20"
          : "border-outline-variant/20"
      }`}
    >
      {/* Column Header */}
      <div className="flex items-center justify-between px-1 py-1">
        <div className="flex items-center gap-2">
          <span
            className={`w-2.5 h-2.5 rounded-full ${STAGE_DOT_COLORS[stage]}`}
          />
          <span className="font-headline text-sm font-bold text-on-surface">
            {stage}
          </span>
          <span className="px-2 py-0.5 rounded-full bg-surface-container-highest text-on-surface text-xs font-bold">
            {leads.length}
          </span>
        </div>
        <span className="text-xs text-outline font-semibold">
          {formatINR(totalValue)}
        </span>
      </div>

      {/* Cards List */}
      <div className="flex flex-col gap-3 flex-1">
        {leads.map((lead) => (
          <LeadCard key={lead.id} lead={lead} />
        ))}
      </div>

      {/* Quick Add Button */}
      {onQuickAdd && (
        <button
          onClick={() => onQuickAdd(stage)}
          className="w-full py-2 rounded-xl border border-dashed border-outline-variant/60 hover:border-primary-container text-on-surface-variant hover:text-primary text-xs font-semibold flex items-center justify-center gap-1.5 transition-all mt-2 cursor-pointer"
        >
          <span className="material-symbols-outlined text-[16px]">add</span>
          <span>Add lead to {stage}</span>
        </button>
      )}
    </div>
  );
}
