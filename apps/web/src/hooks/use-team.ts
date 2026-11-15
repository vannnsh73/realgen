"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient, ApiError } from "@/lib/api-client";
import { User } from "./use-auth";

export interface WorkspaceInvite {
  id: string;
  workspace_id: string;
  email: string;
  role: "Owner" | "Admin" | "Agent";
  token: string;
  invite_url: string;
  expires_at: string;
  accepted_at: string | null;
  created_at: string;
}

export function useTeam() {
  const queryClient = useQueryClient();

  const membersQuery = useQuery<User[], ApiError>({
    queryKey: ["workspace", "members"],
    queryFn: () => apiClient<User[]>("/workspaces/current/members"),
  });

  const invitesQuery = useQuery<WorkspaceInvite[], ApiError>({
    queryKey: ["workspace", "invites"],
    queryFn: () => apiClient<WorkspaceInvite[]>("/workspaces/current/invites"),
  });

  const createInviteMutation = useMutation({
    mutationFn: (data: { email: string; role: string }) =>
      apiClient<WorkspaceInvite>("/invites", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["workspace", "invites"] });
    },
  });

  return {
    members: membersQuery.data || [],
    isLoadingMembers: membersQuery.isLoading,
    membersError: membersQuery.error,
    invites: invitesQuery.data || [],
    isLoadingInvites: invitesQuery.isLoading,
    invitesError: invitesQuery.error,
    createInvite: createInviteMutation.mutateAsync,
    isCreatingInvite: createInviteMutation.isPending,
  };
}
