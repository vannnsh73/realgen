"use client";

import Link from "next/link";
import { useDraggable } from "@dnd-kit/core";
import { Lead } from "@/hooks/use-leads";
import { formatINR, formatRelativeTime } from "@/lib/formatters";

interface LeadCardProps {
  lead: Lead;
}

export function LeadCard({ lead }: LeadCardProps) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: lead.id,
    data: { lead },
  });

  const style = transform
    ? {
        transform: `translate3d(${transform.x}px, ${transform.y}px, 0)`,
        zIndex: 50,
      }
    : undefined;

  const cleanPhone = lead.phone.replace(/[^\d]/g, "");
  const whatsappUrl = `https://wa.me/${cleanPhone}?text=Hello%20${encodeURIComponent(
    lead.name
  )},%20this%20is%20regarding%20your%20property%20inquiry%20in%20Jaipur.`;

  const budgetDisplay = formatINR(
    lead.qualification.budget_max || lead.qualification.budget_min
  );

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={`group relative flex flex-col bg-surface-container-lowest rounded-xl p-space-md border border-outline-variant/30 shadow-sm hover:shadow-md transition-all ${
        isDragging ? "opacity-60 ring-2 ring-primary shadow-xl" : ""
      }`}
    >
      {/* Drag handle & top bar */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex flex-col min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            {/* Drag Handle */}
            <button
              {...listeners}
              {...attributes}
              className="cursor-grab active:cursor-grabbing text-outline hover:text-on-surface p-0.5 rounded"
              title="Drag lead to another stage"
            >
              <span className="material-symbols-outlined text-[16px]">
                drag_indicator
              </span>
            </button>

            <Link
              href={`/leads/${lead.id}`}
              className="font-headline text-base font-bold text-on-surface hover:text-primary transition-colors truncate"
            >
              {lead.name}
            </Link>

            {/* Score / Heat Badge */}
            {lead.score === "hot" ? (
              <span className="px-2 py-0.5 rounded-full bg-secondary-fixed text-on-secondary-fixed text-[11px] font-bold flex items-center gap-1 shadow-sm shrink-0">
                <span className="material-symbols-outlined text-[12px] text-secondary">
                  local_fire_department
                </span>
                Hot Lead
              </span>
            ) : lead.score === "warm" ? (
              <span className="px-2 py-0.5 rounded-full bg-surface-container-highest text-primary text-[11px] font-semibold shrink-0">
                Warm
              </span>
            ) : (
              <span className="px-2 py-0.5 rounded-full bg-surface-container-low text-outline text-[11px] font-medium shrink-0">
                Cold
              </span>
            )}
          </div>

          <span className="text-xs text-on-surface-variant mt-0.5 truncate">
            {lead.qualification.locality || "Jaipur"}
            {lead.qualification.bhk ? ` • ${lead.qualification.bhk} BHK` : ""}
          </span>
        </div>

        {/* Currency Stat */}
        <span className="font-headline text-base font-bold text-primary shrink-0">
          {budgetDisplay}
        </span>
      </div>

      {/* Property details / preferences chip */}
      {(lead.qualification.locality || lead.qualification.timeline) && (
        <div className="my-2.5 p-2 rounded-lg bg-surface-container-low text-xs flex items-center justify-between">
          <div className="flex items-center gap-1.5 text-on-surface truncate">
            <span className="material-symbols-outlined text-[16px] text-primary">
              apartment
            </span>
            <span className="font-medium truncate">
              {lead.qualification.locality || "Jaipur Location"}
            </span>
          </div>
          {lead.qualification.timeline && (
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-surface-container-lowest text-outline font-medium shrink-0 ml-1">
              {lead.qualification.timeline}
            </span>
          )}
        </div>
      )}

      {/* AI Pitch Note / Summary */}
      {lead.score_reasons && lead.score_reasons.length > 0 && (
        <div className="flex items-start gap-1.5 p-2 rounded-lg bg-secondary-fixed/30 mb-2.5 text-xs">
          <span className="material-symbols-outlined text-[15px] text-secondary shrink-0 mt-0.5">
            neurology
          </span>
          <p className="text-on-secondary-fixed text-[11px] font-medium line-clamp-2">
            <span className="font-bold">AI Note:</span> {lead.score_reasons.join(". ")}
          </p>
        </div>
      )}

      {/* Footer & Fast Triggers */}
      <div className="pt-1 flex items-center justify-between gap-2 border-t border-outline-variant/10 text-xs">
        <div className="flex items-center gap-1.5 min-w-0">
          <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-surface-container text-on-surface text-[10px] truncate">
            <span className="material-symbols-outlined text-[12px] text-emerald-600">
              chat
            </span>
            {lead.source}
          </span>
          <span className="text-outline text-[10px] shrink-0">
            {formatRelativeTime(lead.last_contacted_at || lead.created_at)}
          </span>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          {/* Assigned Agent Pill */}
          {lead.assigned_user_name && (
            <span
              className="text-[10px] px-2 py-0.5 rounded-full bg-surface-container-high text-on-surface-variant font-medium truncate max-w-[80px]"
              title={`Assigned to ${lead.assigned_user_name}`}
            >
              {lead.assigned_user_name}
            </span>
          )}

          {/* WhatsApp Direct Action */}
          <a
            href={whatsappUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="w-7 h-7 rounded-lg bg-emerald-50 hover:bg-emerald-100 text-emerald-700 flex items-center justify-center transition-colors shadow-sm"
            title="Chat on WhatsApp"
            onClick={(e) => e.stopPropagation()}
          >
            <span className="material-symbols-outlined text-[16px]">chat</span>
          </a>

          {/* Lead Details Link */}
          <Link
            href={`/leads/${lead.id}`}
            className="w-7 h-7 rounded-lg bg-surface-container hover:bg-surface-container-high text-on-surface flex items-center justify-center transition-colors"
            title="View Lead Details"
          >
            <span className="material-symbols-outlined text-[16px]">
              visibility
            </span>
          </Link>
        </div>
      </div>
    </div>
  );
}
