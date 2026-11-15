"use client";

import { QueryClient } from "@tanstack/react-query";
import { useState } from "react";

export function useCreateQueryClient() {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 60 * 1000,
            retry: 1,
            refetchOnWindowFocus: false,
          },
        },
      })
  );
  return queryClient;
}
