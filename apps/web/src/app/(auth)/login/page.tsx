"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";

export default function LoginPage() {
  const router = useRouter();
  const queryClient = useQueryClient();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsLoading(true);

    try {
      await apiClient("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      // Invalidate queries and navigate to dashboard
      await queryClient.invalidateQueries({ queryKey: ["auth", "me"] });
      router.push("/");
    } catch (err: any) {
      setError(err.message || "Failed to log in");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface p-4">
      <div className="w-full max-w-md bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-xl p-8 space-y-6">
        {/* Brand header */}
        <div className="text-center space-y-2">
          <div className="inline-flex w-12 h-12 rounded-2xl bg-primary-container text-on-primary items-center justify-center font-headline font-bold text-2xl shadow-sm mb-1">
            R
          </div>
          <h1 className="font-headline text-2xl font-bold tracking-tight text-on-surface">
            Welcome to RealGen
          </h1>
          <p className="text-sm text-on-surface-variant">
            Automation-First CRM for Indian Real Estate Brokers
          </p>
        </div>

        {error && (
          <div className="p-3.5 rounded-xl bg-error-container text-on-error-container text-xs font-medium border border-error/20 flex items-center gap-2">
            <span className="material-symbols-outlined text-[18px]">
              warning
            </span>
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1.5">
              Work Email
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="rohit@apexrealty.in"
              className="w-full px-4 py-2.5 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-2 focus:ring-primary-container transition-all"
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant">
                Password
              </label>
            </div>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••••••"
              className="w-full px-4 py-2.5 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-2 focus:ring-primary-container transition-all"
            />
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="w-full py-3 px-4 rounded-xl bg-primary-container text-on-primary font-headline text-sm font-semibold shadow-sm hover:bg-primary transition-all disabled:opacity-50 cursor-pointer"
          >
            {isLoading ? "Signing in..." : "Sign In to Brokerage"}
          </button>
        </form>

        <div className="text-center pt-2 border-t border-outline-variant/20">
          <p className="text-xs text-on-surface-variant">
            Starting a new agency?{" "}
            <Link
              href="/signup"
              className="text-primary font-semibold hover:underline"
            >
              Register your brokerage
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
