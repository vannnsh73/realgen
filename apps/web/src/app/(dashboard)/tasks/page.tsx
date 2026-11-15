"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";

type Task = { id: string; lead_id: string; title: string; due_at: string; done: boolean };

export default function TasksPage() {
  const client = useQueryClient();
  const { data = [], isLoading, error } = useQuery<Task[]>({ queryKey: ["tasks"], queryFn: () => apiClient("/tasks") });
  const update = useMutation({ mutationFn: (task: Task) => apiClient(`/tasks/${task.id}`, { method: "PATCH", body: JSON.stringify({ done: !task.done }) }), onSuccess: () => client.invalidateQueries({ queryKey: ["tasks"] }) });
  const now = Date.now();
  return <main className="mx-auto flex w-full max-w-5xl flex-col gap-5"><header><h1 className="text-2xl font-bold text-on-surface">Follow-up tasks</h1><p className="text-sm text-on-surface-variant">Your due dates and overdue follow-ups.</p></header>{isLoading ? <p>Loading tasks…</p> : error ? <p role="alert">Could not load tasks. Refresh to retry.</p> : data.length ? data.map((task) => <article key={task.id} className={`flex items-center justify-between gap-4 rounded-2xl border p-4 ${!task.done && Date.parse(task.due_at) < now ? "border-error/50 bg-error-container/20" : "border-outline-variant/30 bg-surface-container-lowest"}`}><div><p className={task.done ? "text-sm line-through opacity-60" : "text-sm font-semibold"}>{task.title}</p><p className="mt-1 text-xs text-on-surface-variant">Due {new Date(task.due_at).toLocaleString()} · <Link className="underline" href={`/leads/${task.lead_id}`}>Open lead</Link></p></div><button onClick={() => update.mutate(task)} className="rounded-lg bg-surface-container-high px-3 py-2 text-xs font-semibold">{task.done ? "Reopen" : "Complete"}</button></article>) : <p className="rounded-2xl bg-surface-container-low p-8 text-center text-sm">No tasks assigned. Create a follow-up from a lead.</p>}</main>;
}
