"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";

type Visit = { id: string; lead_id: string; property_id: string; scheduled_at: string; status: string };

export default function SiteVisitsPage() {
  const client = useQueryClient();
  const { data = [], isLoading, error } = useQuery<Visit[]>({ queryKey: ["visits"], queryFn: () => apiClient("/visits") });
  const outcome = useMutation({ mutationFn: ({ id, status }: { id: string; status: string }) => apiClient(`/visits/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }), onSuccess: () => { client.invalidateQueries({ queryKey: ["visits"] }); client.invalidateQueries({ queryKey: ["tasks"] }); } });
  return <main className="mx-auto flex w-full max-w-5xl flex-col gap-5"><header><h1 className="text-2xl font-bold text-on-surface">Site visits</h1><p className="text-sm text-on-surface-variant">Upcoming appointments and visit outcomes.</p></header>{isLoading ? <p>Loading visits…</p> : error ? <p role="alert">Could not load visits. Refresh to retry.</p> : data.length ? data.map((visit) => <article key={visit.id} className="rounded-2xl border border-outline-variant/30 bg-surface-container-lowest p-4"><p className="font-semibold">{new Date(visit.scheduled_at).toLocaleString()}</p><p className="mt-1 text-sm text-on-surface-variant">Status: {visit.status} · Property {visit.property_id}</p><div className="mt-3 flex flex-wrap items-center gap-3"><Link href={`/leads/${visit.lead_id}`} className="text-xs font-semibold text-primary underline">Open lead</Link>{visit.status === "scheduled" && <><button onClick={() => outcome.mutate({ id: visit.id, status: "done" })} className="rounded-lg bg-secondary-container px-3 py-2 text-xs font-semibold">Mark visited</button><button onClick={() => outcome.mutate({ id: visit.id, status: "no_show" })} className="rounded-lg bg-error-container px-3 py-2 text-xs font-semibold">Mark no-show</button></>}</div></article>) : <p className="rounded-2xl bg-surface-container-low p-8 text-center text-sm">No visits booked yet. Book one from a qualified lead.</p>}</main>;
}
