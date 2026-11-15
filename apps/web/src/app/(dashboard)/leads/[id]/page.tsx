"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { LeadStatus, useLead, useLeadMutations, useLeadTimeline } from "@/hooks/use-leads";
import { useTeam } from "@/hooks/use-team";
import { formatINR, formatRelativeTime } from "@/lib/formatters";
import { apiClient } from "@/lib/api-client";

const ALL_STAGES: LeadStatus[] = [
  "New",
  "Contacted",
  "Qualified",
  "Site Visit",
  "Negotiation",
  "Won",
  "Lost",
];

export default function LeadDetailPage() {
  const params = useParams();
  const id = params.id as string;

  const { data: lead, isLoading, error, refetch } = useLead(id);
  const { data: timeline = [], isLoading: isLoadingTimeline } = useLeadTimeline(id);
  const { members } = useTeam();
  const { updateLead, assignLead, addInteraction } = useLeadMutations();
  const queryClient = useQueryClient();
  const { data: consentRecords = [] } = useQuery<Array<{ revoked_at: string | null }>>({ queryKey: ["leads", id, "consents"], queryFn: () => apiClient(`/leads/${id}/consents`), enabled: !!lead });
  const hasActiveConsent = !lead?.opted_out && consentRecords.some((record) => !record.revoked_at);
  const { data: matches = [] } = useQuery<Array<{ id: string; title: string; locality: string; price: number; bhk: number; brochure_url?: string | null }>>({ queryKey: ["leads", id, "matches"], queryFn: () => apiClient(`/leads/${id}/properties/matches`), enabled: !!lead });

  const [noteBody, setNoteBody] = useState("");
  const [interactionType, setInteractionType] = useState<"note" | "call_log">("note");
  const [lostReasonInput, setLostReasonInput] = useState("");
  const [showLostDialog, setShowLostDialog] = useState(false);
  const [newTag, setNewTag] = useState("");
  const [taskTitle, setTaskTitle] = useState("");
  const [taskDue, setTaskDue] = useState("");
  const [visitProperty, setVisitProperty] = useState("");
  const [visitTime, setVisitTime] = useState("");
  const [budgetInput, setBudgetInput] = useState("");
  const [localityInput, setLocalityInput] = useState("");
  const [bhkInput, setBhkInput] = useState("");
  const [timelineInput, setTimelineInput] = useState("");
  const consent = useMutation({ mutationFn: () => apiClient(`/leads/${id}/consents`, { method: "POST", body: JSON.stringify({ wording: "Buyer explicitly agreed to receive WhatsApp messages about property inquiry.", source: "Agent recorded" }) }), onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["inbox"] }); queryClient.invalidateQueries({ queryKey: ["leads", id, "consents"] }); } });
  const optOut = useMutation({ mutationFn: () => apiClient(`/leads/${id}/opt-out`, { method: "POST" }), onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["leads", id] }); queryClient.invalidateQueries({ queryKey: ["leads", id, "consents"] }); } });
  const exportLead = useMutation({ mutationFn: async () => {
    const response = await fetch(`/api/v1/leads/${id}/export`, { credentials: "include" });
    if (!response.ok) throw new Error("Could not export lead data");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `lead-${id}.json`;
    link.click();
    URL.revokeObjectURL(url);
  } });
  const createTask = useMutation({ mutationFn: () => apiClient("/tasks", { method: "POST", body: JSON.stringify({ lead_id: id, title: taskTitle, due_at: new Date(taskDue).toISOString(), assignee: lead?.assigned_to }) }), onSuccess: () => { setTaskTitle(""); setTaskDue(""); queryClient.invalidateQueries({ queryKey: ["tasks"] }); } });
  const createVisit = useMutation({ mutationFn: () => apiClient("/visits", { method: "POST", body: JSON.stringify({ lead_id: id, property_id: visitProperty, scheduled_at: new Date(visitTime).toISOString() }) }), onSuccess: () => { setVisitProperty(""); setVisitTime(""); queryClient.invalidateQueries({ queryKey: ["visits"] }); queryClient.invalidateQueries({ queryKey: ["leads", id] }); } });

  if (isLoading) {
    return <LoadingSkeleton rows={6} />;
  }

  if (error || !lead) {
    return <ErrorState message={error?.message || "Lead not found"} onRetry={() => refetch()} />;
  }

  const handleStageChange = (newStatus: LeadStatus) => {
    if (newStatus === "Lost") {
      setShowLostDialog(true);
    } else {
      updateLead.mutate({ id: lead.id, data: { status: newStatus } });
    }
  };

  const handleConfirmLost = () => {
    updateLead.mutate({
      id: lead.id,
      data: { status: "Lost", lost_reason: lostReasonInput || "Client unresponsive or bought elsewhere" },
    });
    setShowLostDialog(false);
  };

  const handleAssignChange = (newAgentId: string) => {
    assignLead.mutate({ id: lead.id, assignedTo: newAgentId });
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteBody.trim()) return;

    await addInteraction.mutateAsync({
      leadId: lead.id,
      type: interactionType,
      body: noteBody.trim(),
    });
    setNoteBody("");
  };

  const handleAddTag = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && newTag.trim()) {
      e.preventDefault();
      const updatedTags = Array.from(new Set([...lead.tags, newTag.trim()]));
      updateLead.mutate({ id: lead.id, data: { tags: updatedTags } });
      setNewTag("");
    }
  };

  const handleRemoveTag = (tagToRemove: string) => {
    const updatedTags = lead.tags.filter((t) => t !== tagToRemove);
    updateLead.mutate({ id: lead.id, data: { tags: updatedTags } });
  };

  const cleanPhone = lead.phone.replace(/[^\d]/g, "");
  const missingQualification = [
    !lead.qualification.budget_min && !lead.qualification.budget_max ? "Budget range" : null,
    !lead.qualification.locality ? "Preferred locality" : null,
    !lead.qualification.bhk ? "BHK preference" : null,
    !lead.qualification.timeline ? "Buying timeline" : null,
    !lead.qualification.purpose ? "Purchase purpose" : null,
    lead.qualification.loan_needed === null ? "Loan requirement" : null,
  ].filter((item): item is string => Boolean(item));
  const nextQuestion = missingQualification[0]
    ? `Hi ${lead.name}, thanks for your property inquiry. Could you share your ${missingQualification[0].toLowerCase()}?`
    : `Hi ${lead.name}, thanks for sharing your requirements. Would you like to discuss a site visit?`;
  const whatsappUrl = `https://wa.me/${cleanPhone}?text=Hello%20${encodeURIComponent(
    lead.name
  )}%2C%20${encodeURIComponent(nextQuestion)}`;

  return (
    <div className="flex flex-col gap-6 max-w-6xl mx-auto pb-12">
      {/* Top Breadcrumb */}
      <div className="flex items-center gap-2 text-xs text-outline">
        <Link href="/leads" className="hover:text-primary transition-colors flex items-center gap-1">
          <span className="material-symbols-outlined text-[16px]">arrow_back</span>
          <span>Back to Leads Pipeline</span>
        </Link>
        <span>/</span>
        <span className="text-on-surface font-semibold">{lead.name}</span>
      </div>

      {/* Main Header Card */}
      <div className="p-6 rounded-2xl bg-surface-container-lowest border border-outline-variant/30 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-start gap-4">
          <div className="w-14 h-14 rounded-2xl bg-primary-container text-on-primary flex items-center justify-center font-headline text-2xl font-bold shrink-0">
            {lead.name.charAt(0).toUpperCase()}
          </div>
          <div className="space-y-1">
            <div className="flex items-center gap-2.5 flex-wrap">
              <h1 className="font-headline text-2xl font-bold text-on-surface">
                {lead.name}
              </h1>

              {/* Heat Score Badge */}
              <span
                className={`px-2.5 py-0.5 rounded-full text-xs font-bold flex items-center gap-1 ${
                  lead.score === "hot"
                    ? "bg-secondary-fixed text-on-secondary-fixed shadow-sm"
                    : lead.score === "warm"
                    ? "bg-surface-container-highest text-primary font-semibold"
                    : "bg-surface-container-low text-outline"
                }`}
              >
                {lead.score === "hot" && (
                  <span className="material-symbols-outlined text-[14px] text-secondary">
                    local_fire_department
                  </span>
                )}
                {lead.score === "hot" ? "Hot Lead (High Intent)" : `${lead.score.toUpperCase()} Lead`}
              </span>
            </div>

            <div className="flex items-center gap-3 text-xs text-on-surface-variant flex-wrap">
              <span className="font-mono">{lead.phone}</span>
              {lead.email && (
                <>
                  <span className="text-outline">•</span>
                  <span>{lead.email}</span>
                </>
              )}
              <span className="text-outline">•</span>
              <span>Source: <strong className="text-on-surface">{lead.source}</strong></span>
              <span className="text-outline">•</span>
              <span>Created {formatRelativeTime(lead.created_at)}</span>
            </div>
          </div>
        </div>

        {/* Stage & Fast Actions */}
        <div className="flex items-center gap-3 flex-wrap">
          {/* Stage Selector */}
          <div className="flex flex-col gap-1">
            <span className="text-[10px] font-bold uppercase tracking-wider text-outline">
              Pipeline Stage
            </span>
            <select
              value={lead.status}
              onChange={(e) => handleStageChange(e.target.value as LeadStatus)}
              className="px-3 py-1.5 rounded-xl border border-outline-variant/40 bg-surface-container-low text-xs font-bold text-on-surface outline-none cursor-pointer"
            >
              {ALL_STAGES.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>

          {/* Assigned Agent Selector */}
          <div className="flex flex-col gap-1">
            <span className="text-[10px] font-bold uppercase tracking-wider text-outline">
              Assigned Agent
            </span>
            <select
              value={lead.assigned_to || ""}
              onChange={(e) => handleAssignChange(e.target.value)}
              className="px-3 py-1.5 rounded-xl border border-outline-variant/40 bg-surface-container-low text-xs font-semibold text-on-surface outline-none cursor-pointer"
            >
              <option value="" disabled>
                Select Agent
              </option>
              {members.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name} ({m.role})
                </option>
              ))}
            </select>
          </div>

          {/* WhatsApp Direct Action */}
          <div className="flex flex-col gap-1 self-end">
            <span className="text-[10px] font-bold uppercase tracking-wider text-transparent">
              Action
            </span>
            {hasActiveConsent ? <a
              href={whatsappUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold shadow-sm transition-all"
            >
              <span className="material-symbols-outlined text-[16px]">chat</span>
              <span>WhatsApp</span>
            </a> : <span className="rounded-xl bg-surface-container-high px-3.5 py-2 text-xs text-on-surface-variant">Record consent first</span>}
          </div>
        </div>
      </div>

      <section className="p-5 rounded-2xl bg-surface-container-lowest border border-outline-variant/30 shadow-sm space-y-3">
        <div className="flex items-center justify-between gap-3 flex-wrap">
          <div>
            <h2 className="font-headline text-base font-bold text-on-surface">Qualification follow-up</h2>
            <p className="text-xs text-on-surface-variant mt-1">Manually ask one question at a time and update the answers in the qualification matrix.</p>
          </div>
          <span className="px-2.5 py-1 rounded-full bg-surface-container-high text-xs font-semibold text-on-surface-variant">
            {missingQualification.length ? `${missingQualification.length} details to ask` : "Requirements captured"}
          </span>
        </div>
        {missingQualification.length ? (
          <div className="flex flex-wrap gap-2">
            {missingQualification.map((item) => (
              <span key={item} className="px-2.5 py-1 rounded-lg bg-surface-container-low text-xs text-on-surface">{item}</span>
            ))}
          </div>
        ) : (
          <p className="text-xs text-secondary font-semibold">Budget, locality, BHK, timeline, purpose and loan need are recorded.</p>
        )}
        <a href={whatsappUrl} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold shadow-sm transition-all">
          <span className="material-symbols-outlined text-[16px]">chat</span>
          {missingQualification.length ? `Ask about ${missingQualification[0]}` : "Discuss a site visit"}
        </a>
      </section>

      {/* Lost Reason Alert (if lost) */}
      {lead.status === "Lost" && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="material-symbols-outlined text-[18px]">cancel</span>
            <span>
              <strong>Deal Lost:</strong> {lead.lost_reason || "No lost reason specified"}
            </span>
          </div>
          <button
            onClick={() => setShowLostDialog(true)}
            className="text-rose-900 font-bold hover:underline"
          >
            Edit Reason
          </button>
        </div>
      )}

      <section className="grid gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-outline-variant/30 bg-surface-container-lowest p-5 space-y-3">
          <h2 className="font-headline font-bold">WhatsApp consent</h2>
          <p className="text-xs text-on-surface-variant">Record only after the buyer explicitly agrees. Inbox replies are manual and consent-gated.</p>
          <div className="flex flex-wrap gap-2"><button onClick={() => consent.mutate()} disabled={consent.isPending || lead.opted_out || hasActiveConsent} className="rounded-lg bg-primary-container px-3 py-2 text-xs font-semibold text-on-primary disabled:opacity-50">{hasActiveConsent ? "Consent recorded" : "Record buyer consent"}</button><button onClick={() => optOut.mutate()} disabled={optOut.isPending || lead.opted_out} className="rounded-lg border px-3 py-2 text-xs font-semibold text-error">Mark opted out</button><button onClick={() => exportLead.mutate()} disabled={exportLead.isPending} className="rounded-lg border px-3 py-2 text-xs font-semibold">{exportLead.isPending ? "Exporting…" : "Export lead data"}</button>{lead.opted_out && <span className="self-center text-xs font-bold text-error">Messaging stopped · opted out</span>}</div>
        </div>
        <form onSubmit={(e) => { e.preventDefault(); createTask.mutate(); }} className="rounded-2xl border border-outline-variant/30 bg-surface-container-lowest p-5 space-y-3">
          <h2 className="font-headline font-bold">Schedule follow-up</h2><input required value={taskTitle} onChange={(e) => setTaskTitle(e.target.value)} placeholder="Call buyer about shortlist" className="w-full rounded-xl border p-3 text-sm"/><input required type="datetime-local" value={taskDue} onChange={(e) => setTaskDue(e.target.value)} className="w-full rounded-xl border p-3 text-sm"/><button disabled={createTask.isPending} className="rounded-lg bg-primary-container px-3 py-2 text-xs font-semibold text-on-primary">{createTask.isPending ? "Saving…" : "Create task"}</button>
        </form>
      </section>

      <section className="rounded-2xl border border-outline-variant/30 bg-surface-container-lowest p-5 space-y-3">
        <div><h2 className="font-headline font-bold">Matching properties</h2><p className="text-xs text-on-surface-variant">Available listings from this workspace that fit the recorded budget, locality and BHK.</p></div>
        {matches.length ? <form onSubmit={(e) => { e.preventDefault(); createVisit.mutate(); }} className="grid gap-3 sm:grid-cols-3"><select required value={visitProperty} onChange={(e) => setVisitProperty(e.target.value)} className="rounded-xl border p-3 text-sm"><option value="">Choose a property</option>{matches.map((property) => <option key={property.id} value={property.id}>{property.title} · {property.locality} · {property.bhk} BHK · {formatINR(property.price)}</option>)}</select><input required type="datetime-local" value={visitTime} onChange={(e) => setVisitTime(e.target.value)} className="rounded-xl border p-3 text-sm"/><button disabled={createVisit.isPending} className="rounded-xl bg-primary-container p-3 text-sm font-semibold text-on-primary">Book site visit</button></form> : <p className="rounded-xl bg-surface-container-low p-4 text-sm text-on-surface-variant">No matching available properties yet. Check that inventory has the buyer’s locality, BHK and budget.</p>}
        {matches.length > 0 && <div className="grid gap-2 pt-1 sm:grid-cols-2">{matches.map((property) => { const cardText = `${property.title} in ${property.locality} · ${property.bhk} BHK · ${formatINR(property.price)}${property.brochure_url ? ` · Brochure: ${property.brochure_url}` : ""}`; return <div key={property.id} className="flex items-center justify-between gap-3 rounded-xl bg-surface-container-low p-3"><span className="text-xs font-medium">{property.title} · {formatINR(property.price)}</span>{hasActiveConsent ? <a target="_blank" rel="noopener noreferrer" href={`https://wa.me/${cleanPhone}?text=${encodeURIComponent(cardText)}`} className="shrink-0 text-xs font-bold text-primary underline">Share on WhatsApp</a> : <span className="shrink-0 text-[10px] text-outline">Consent required</span>}</div>; })}</div>}
      </section>

      <form onSubmit={(e) => { e.preventDefault(); updateLead.mutate({ id: lead.id, data: { qualification: { ...lead.qualification, budget_max: budgetInput ? Number(budgetInput) : lead.qualification.budget_max, locality: localityInput || lead.qualification.locality, bhk: bhkInput ? Number(bhkInput) : lead.qualification.bhk, timeline: timelineInput || lead.qualification.timeline } } }); }} className="rounded-2xl border border-outline-variant/30 bg-surface-container-lowest p-5 space-y-3">
        <div><h2 className="font-headline font-bold">Update buyer qualification</h2><p className="text-xs text-on-surface-variant">Record answers from your conversation; the lead score updates automatically.</p></div>
        <div className="grid gap-3 sm:grid-cols-2"><input type="number" min="0" value={budgetInput} onChange={(e) => setBudgetInput(e.target.value)} placeholder={`Budget max (current: ${lead.qualification.budget_max ? formatINR(lead.qualification.budget_max) : "not set"})`} className="rounded-xl border p-3 text-sm"/><input value={localityInput} onChange={(e) => setLocalityInput(e.target.value)} placeholder={`Locality (current: ${lead.qualification.locality || "not set"})`} className="rounded-xl border p-3 text-sm"/><select value={bhkInput} onChange={(e) => setBhkInput(e.target.value)} className="rounded-xl border p-3 text-sm"><option value="">BHK (current: {lead.qualification.bhk || "not set"})</option>{[1,2,3,4,5].map((n) => <option key={n} value={n}>{n} BHK</option>)}</select><select value={timelineInput} onChange={(e) => setTimelineInput(e.target.value)} className="rounded-xl border p-3 text-sm"><option value="">Timeline (current: {lead.qualification.timeline || "not set"})</option><option>Within 30 days</option><option>Within 3 months</option><option>3-6 months</option><option>Exploring</option></select></div>
        <button disabled={updateLead.isPending} className="rounded-lg bg-primary-container px-3 py-2 text-xs font-semibold text-on-primary">{updateLead.isPending ? "Saving…" : "Save qualification"}</button>
      </form>

      {/* Grid: 2 Columns (5 cols left, 7 cols right) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* LEFT COLUMN: Qualification Matrix & Attribution (5 cols) */}
        <div className="lg:col-span-5 flex flex-col gap-6">
          {/* Qualification Matrix Card */}
          <div className="p-6 rounded-2xl bg-surface-container-lowest border border-outline-variant/30 shadow-sm space-y-4">
            <div className="flex items-center justify-between border-b border-outline-variant/20 pb-3">
              <h2 className="font-headline text-base font-bold text-on-surface flex items-center gap-2">
                <span className="material-symbols-outlined text-primary-container text-[20px]">
                  fact_check
                </span>
                <span>Qualification Matrix</span>
              </h2>
              <span className="text-xs font-bold text-primary font-headline">
                {formatINR(lead.qualification.budget_max || lead.qualification.budget_min)}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-4 text-xs">
              <div className="p-3 rounded-xl bg-surface-container-low space-y-1">
                <span className="text-outline uppercase tracking-wider text-[10px] font-bold">
                  Target Locality
                </span>
                <div className="font-semibold text-on-surface">
                  {lead.qualification.locality || "Not specified"}
                </div>
              </div>

              <div className="p-3 rounded-xl bg-surface-container-low space-y-1">
                <span className="text-outline uppercase tracking-wider text-[10px] font-bold">
                  BHK Preference
                </span>
                <div className="font-semibold text-on-surface">
                  {lead.qualification.bhk ? `${lead.qualification.bhk} BHK` : "Any"}
                </div>
              </div>

              <div className="p-3 rounded-xl bg-surface-container-low space-y-1">
                <span className="text-outline uppercase tracking-wider text-[10px] font-bold">
                  Buying Timeline
                </span>
                <div className="font-semibold text-on-surface">
                  {lead.qualification.timeline || "Exploring"}
                </div>
              </div>

              <div className="p-3 rounded-xl bg-surface-container-low space-y-1">
                <span className="text-outline uppercase tracking-wider text-[10px] font-bold">
                  Purpose
                </span>
                <div className="font-semibold text-on-surface">
                  {lead.qualification.purpose || "Self Use"}
                </div>
              </div>
            </div>

            {/* Score Reasons Explainability (FR-13) */}
            {lead.score_reasons && lead.score_reasons.length > 0 && (
              <div className="p-3.5 rounded-xl bg-surface-container-low border border-outline-variant/30 space-y-1.5">
                <span className="text-[10px] font-bold uppercase tracking-wider text-outline flex items-center gap-1">
                  <span className="material-symbols-outlined text-[14px]">psychology</span>
                  Why this lead is marked {lead.score.toUpperCase()}:
                </span>
                <ul className="list-disc pl-4 text-xs text-on-surface-variant space-y-0.5">
                  {lead.score_reasons.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {/* Tags & Campaign Attribution */}
          <div className="p-6 rounded-2xl bg-surface-container-lowest border border-outline-variant/30 shadow-sm space-y-4">
            <h3 className="font-headline text-sm font-bold text-on-surface uppercase tracking-wider">
              Tags &amp; Segmentation
            </h3>
            <div className="flex flex-wrap gap-1.5">
              {lead.tags.map((tag) => (
                <span
                  key={tag}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-surface-container text-xs font-semibold text-on-surface"
                >
                  <span>{tag}</span>
                  <button
                    onClick={() => handleRemoveTag(tag)}
                    className="hover:text-error text-outline"
                  >
                    ✕
                  </button>
                </span>
              ))}
              <input
                type="text"
                value={newTag}
                onChange={(e) => setNewTag(e.target.value)}
                onKeyDown={handleAddTag}
                placeholder="+ Add tag & press Enter"
                className="px-2.5 py-1 rounded-lg bg-surface-container-low text-xs text-on-surface outline-none border border-dashed border-outline-variant/50 focus:border-primary-container"
              />
            </div>

            {/* UTM / Source Info */}
            <div className="border-t border-outline-variant/20 pt-3 space-y-2 text-xs">
              <span className="font-bold text-outline uppercase tracking-wider text-[10px]">
                Attribution &amp; Source Data
              </span>
              <div className="grid grid-cols-2 gap-2 text-on-surface-variant">
                <div>Source: <strong className="text-on-surface">{lead.source}</strong></div>
                <div>Campaign: <strong className="text-on-surface">{lead.campaign || "None"}</strong></div>
                {lead.utm?.utm_source && (
                  <div>UTM Source: <span className="font-mono text-outline">{lead.utm.utm_source}</span></div>
                )}
                {lead.utm?.utm_campaign && (
                  <div>UTM Campaign: <span className="font-mono text-outline">{lead.utm.utm_campaign}</span></div>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* RIGHT COLUMN: Interaction Timeline & Note Composer (7 cols) */}
        <div className="lg:col-span-7 flex flex-col gap-6">
          {/* Note / Call Composer Card */}
          <div className="p-6 rounded-2xl bg-surface-container-lowest border border-outline-variant/30 shadow-sm space-y-3">
            <div className="flex items-center justify-between border-b border-outline-variant/20 pb-2">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setInteractionType("note")}
                  className={`px-3 py-1 rounded-lg text-xs font-bold transition-all cursor-pointer ${
                    interactionType === "note"
                      ? "bg-primary-container text-on-primary"
                      : "text-on-surface-variant hover:bg-surface-container-low"
                  }`}
                >
                  📝 Add Broker Note
                </button>
                <button
                  type="button"
                  onClick={() => setInteractionType("call_log")}
                  className={`px-3 py-1 rounded-lg text-xs font-bold transition-all cursor-pointer ${
                    interactionType === "call_log"
                      ? "bg-primary-container text-on-primary"
                      : "text-on-surface-variant hover:bg-surface-container-low"
                  }`}
                >
                  📞 Log Phone Call
                </button>
              </div>
            </div>

            <form onSubmit={handleAddNote} className="space-y-2.5">
              <textarea
                rows={3}
                required
                value={noteBody}
                onChange={(e) => setNoteBody(e.target.value)}
                placeholder={
                  interactionType === "call_log"
                    ? "Logged call outcome: Client confirmed interest in Vaishali 3 BHK..."
                    : "Add private note for yourself or assigned agent..."
                }
                className="w-full p-3 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-xs outline-none focus:ring-1 focus:ring-primary-container resize-none"
              />
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={addInteraction.isPending || !noteBody.trim()}
                  className="px-4 py-1.5 rounded-xl bg-primary-container text-on-primary text-xs font-semibold hover:bg-primary transition-all disabled:opacity-50 cursor-pointer"
                >
                  {addInteraction.isPending ? "Saving..." : "Save to Timeline"}
                </button>
              </div>
            </form>
          </div>

          {/* Timeline Stream */}
          <div className="p-6 rounded-2xl bg-surface-container-lowest border border-outline-variant/30 shadow-sm space-y-4">
            <h3 className="font-headline text-base font-bold text-on-surface flex items-center gap-2">
              <span className="material-symbols-outlined text-[20px] text-primary-container">
                history
              </span>
              <span>Activity Timeline &amp; History</span>
            </h3>

            {isLoadingTimeline ? (
              <LoadingSkeleton rows={3} />
            ) : timeline.length === 0 ? (
              <div className="text-center py-8 text-xs text-outline">
                No activity recorded on this lead yet.
              </div>
            ) : (
              <div className="relative border-l border-outline-variant/30 ml-4 space-y-6">
                {timeline.map((item) => (
                  <div key={item.id} className="relative pl-6">
                    {/* Event Dot */}
                    <div
                      className={`absolute -left-2.5 top-0 w-5 h-5 rounded-full flex items-center justify-center text-[11px] shadow-sm ${
                        item.type === "intake"
                          ? "bg-primary-container text-on-primary"
                          : item.type === "status_change"
                          ? "bg-secondary-container text-on-secondary-fixed"
                          : item.type === "call_log"
                          ? "bg-blue-600 text-white"
                          : item.type === "merge"
                          ? "bg-purple-600 text-white"
                          : "bg-surface-container-highest text-on-surface"
                      }`}
                    >
                      <span className="material-symbols-outlined text-[13px]">
                        {item.type === "intake"
                          ? "input"
                          : item.type === "status_change"
                          ? "sync_alt"
                          : item.type === "call_log"
                          ? "call"
                          : item.type === "merge"
                          ? "merge"
                          : "notes"}
                      </span>
                    </div>

                    {/* Event Content */}
                    <div className="p-3.5 rounded-xl bg-surface-container-low text-xs space-y-1">
                      <div className="flex items-center justify-between text-outline text-[10px]">
                        <span className="font-bold uppercase tracking-wider text-on-surface">
                          {item.type.replace("_", " ")}
                        </span>
                        <span>{formatRelativeTime(item.created_at)}</span>
                      </div>
                      <p className="text-on-surface whitespace-pre-wrap">{item.body}</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Lost Reason Dialog */}
      {showLostDialog && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-on-surface/40 backdrop-blur-sm p-4">
          <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-xl w-full max-w-md p-6 space-y-4">
            <h3 className="font-headline text-lg font-bold text-on-surface">
              Record Reason for Lost Deal (FR-12)
            </h3>
            <p className="text-xs text-on-surface-variant">
              Capturing lost reasons helps your agency analyze deal drop-off trends in reports.
            </p>
            <textarea
              rows={3}
              value={lostReasonInput}
              onChange={(e) => setLostReasonInput(e.target.value)}
              placeholder="e.g. Budget mismatch, bought in another project, loan rejected..."
              className="w-full p-3 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-xs outline-none focus:ring-1 focus:ring-primary-container resize-none"
            />
            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                onClick={() => setShowLostDialog(false)}
                className="px-4 py-2 rounded-xl text-xs font-medium text-on-surface-variant hover:bg-surface-container-low"
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmLost}
                className="px-4 py-2 rounded-xl bg-error text-on-error text-xs font-semibold shadow-sm hover:opacity-90"
              >
                Mark Deal as Lost
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
