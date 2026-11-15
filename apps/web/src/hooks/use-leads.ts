"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient, ApiError } from "@/lib/api-client";

export type LeadStatus =
  | "New"
  | "Contacted"
  | "Qualified"
  | "Site Visit"
  | "Negotiation"
  | "Won"
  | "Lost";

export type LeadScore = "hot" | "warm" | "cold";

export interface Lead {
  id: string;
  workspace_id: string;
  name: string;
  phone: string;
  email: string | null;
  source: string;
  campaign: string | null;
  utm: Record<string, any>;
  status: LeadStatus;
  score: LeadScore;
  score_reasons: string[];
  ai_summary: string | null;
  lost_reason: string | null;
  qualification: {
    budget_min: number | null;
    budget_max: number | null;
    locality: string | null;
    bhk: number | null;
    timeline: string | null;
    purpose: string | null;
    loan_needed: boolean | null;
  };
  assigned_to: string | null;
  assigned_user_name: string | null;
  tags: string[];
  ai_enabled: boolean;
  opted_out: boolean;
  last_contacted_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface LeadStageStat {
  status: LeadStatus;
  count: number;
  total_budget: number;
}

export interface LeadPipelineStats {
  total_leads: number;
  total_pipeline_value: number;
  stages: LeadStageStat[];
  hot_leads_count: number;
}

export interface Interaction {
  id: string;
  lead_id: string;
  workspace_id: string;
  type: string;
  body: string;
  sender: string;
  metadata: Record<string, any>;
  created_at: string;
}

export interface LeadsFilterParams {
  status?: string;
  locality?: string;
  score?: string;
  source?: string;
  search?: string;
}

export function useLeads(filters: LeadsFilterParams = {}) {
  const params = new URLSearchParams();
  if (filters.status) params.append("status", filters.status);
  if (filters.locality) params.append("locality", filters.locality);
  if (filters.score) params.append("score", filters.score);
  if (filters.source) params.append("source", filters.source);
  if (filters.search) params.append("search", filters.search);

  const queryString = params.toString() ? `?${params.toString()}` : "";

  return useQuery<Lead[], ApiError>({
    queryKey: ["leads", filters],
    queryFn: () => apiClient<Lead[]>(`/leads${queryString}`),
  });
}

export function useLeadStats() {
  return useQuery<LeadPipelineStats, ApiError>({
    queryKey: ["leads", "stats"],
    queryFn: () => apiClient<LeadPipelineStats>("/leads/stats"),
  });
}

export function useLead(id: string) {
  return useQuery<Lead, ApiError>({
    queryKey: ["leads", id],
    queryFn: () => apiClient<Lead>(`/leads/${id}`),
    enabled: !!id,
  });
}

export function useLeadTimeline(id: string) {
  return useQuery<Interaction[], ApiError>({
    queryKey: ["leads", id, "timeline"],
    queryFn: () => apiClient<Interaction[]>(`/leads/${id}/interactions`),
    enabled: !!id,
  });
}

export function useLeadMutations() {
  const queryClient = useQueryClient();

  const createLead = useMutation({
    mutationFn: (data: Partial<Lead>) =>
      apiClient<Lead>("/leads", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["leads"] });
    },
  });

  const updateLead = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Partial<Lead> }) =>
      apiClient<Lead>(`/leads/${id}`, {
        method: "PATCH",
        body: JSON.stringify(data),
      }),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["leads"] });
      queryClient.setQueryData(["leads", updated.id], updated);
    },
  });

  const assignLead = useMutation({
    mutationFn: ({ id, assignedTo }: { id: string; assignedTo: string }) =>
      apiClient<Lead>(`/leads/${id}/assign`, {
        method: "PATCH",
        body: JSON.stringify({ assigned_to: assignedTo }),
      }),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["leads"] });
      queryClient.setQueryData(["leads", updated.id], updated);
    },
  });

  const addInteraction = useMutation({
    mutationFn: ({
      leadId,
      type,
      body,
    }: {
      leadId: string;
      type: string;
      body: string;
    }) =>
      apiClient<Interaction>(`/leads/${leadId}/interactions`, {
        method: "POST",
        body: JSON.stringify({ type, body }),
      }),
    onSuccess: (_, vars) => {
      queryClient.invalidateQueries({
        queryKey: ["leads", vars.leadId, "timeline"],
      });
      queryClient.invalidateQueries({ queryKey: ["leads", vars.leadId] });
    },
  });

  return {
    createLead,
    updateLead,
    assignLead,
    addInteraction,
  };
}
