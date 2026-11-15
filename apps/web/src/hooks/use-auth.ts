"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { apiClient, ApiError } from "@/lib/api-client";

export interface User {
  id: string;
  name: string;
  email: string;
  role: "Owner" | "Admin" | "Agent";
  workspace_id: string;
  active: boolean;
  created_at: string;
}

export interface Workspace {
  id: string;
  name: string;
  plan: string;
  settings: Record<string, any>;
  whatsapp_config: Record<string, any>;
  created_at: string;
}

export interface AuthResponse {
  user: User;
  workspace: Workspace;
  message: string;
}

export function useAuth() {
  const router = useRouter();
  const queryClient = useQueryClient();

  const { data, isLoading, error } = useQuery<AuthResponse, ApiError>({
    queryKey: ["auth", "me"],
    queryFn: () => apiClient<AuthResponse>("/auth/me"),
    retry: false,
  });

  const logoutMutation = useMutation({
    mutationFn: () => apiClient<{ message: string }>("/auth/logout", { method: "POST" }),
    onSuccess: () => {
      queryClient.setQueryData(["auth", "me"], null);
      queryClient.invalidateQueries();
      router.push("/login");
    },
  });

  return {
    user: data?.user,
    workspace: data?.workspace,
    isAuthenticated: !!data?.user,
    isLoading,
    error,
    logout: logoutMutation.mutate,
    isLoggingOut: logoutMutation.isPending,
  };
}
