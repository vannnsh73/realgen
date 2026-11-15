"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";

interface InvitePreview {
  email: string;
  role: string;
  workspace_name: string;
  expires_at: string;
}

export default function AcceptInvitePage() {
  const params = useParams();
  const token = params.token as string;
  const router = useRouter();
  const queryClient = useQueryClient();

  const [preview, setPreview] = useState<InvitePreview | null>(null);
  const [isLoadingPreview, setIsLoadingPreview] = useState(true);
  const [previewError, setPreviewError] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  useEffect(() => {
    async function loadPreview() {
      try {
        const data = await apiClient<InvitePreview>(`/invites/${token}`);
        setPreview(data);
      } catch (err: any) {
        setPreviewError(err.message || "Invalid or expired invitation link.");
      } finally {
        setIsLoadingPreview(false);
      }
    }
    if (token) {
      loadPreview();
    }
  }, [token]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitError(null);
    setIsSubmitting(true);

    try {
      await apiClient("/invites/accept", {
        method: "POST",
        body: JSON.stringify({
          token,
          name,
          password,
        }),
      });
      await queryClient.invalidateQueries({ queryKey: ["auth", "me"] });
      router.push("/");
    } catch (err: any) {
      setSubmitError(err.message || "Failed to accept invitation");
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isLoadingPreview) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-surface p-4">
        <div className="flex flex-col items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-primary-container text-on-primary flex items-center justify-center font-headline font-bold text-xl animate-pulse">
            R
          </div>
          <p className="text-sm text-on-surface-variant">
            Validating invitation link...
          </p>
        </div>
      </div>
    );
  }

  if (previewError) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-surface p-4">
        <div className="w-full max-w-md bg-surface-container-lowest border border-error/30 rounded-2xl shadow-xl p-8 text-center space-y-4">
          <div className="w-12 h-12 rounded-full bg-error-container text-error flex items-center justify-center mx-auto">
            <span className="material-symbols-outlined text-[24px]">error</span>
          </div>
          <h2 className="font-headline text-xl font-bold text-on-surface">
            Invitation Expired or Invalid
          </h2>
          <p className="text-sm text-on-surface-variant">{previewError}</p>
          <div className="pt-2">
            <button
              onClick={() => router.push("/login")}
              className="px-4 py-2 bg-surface-container-low hover:bg-surface-container text-on-surface text-sm font-semibold rounded-xl transition-all"
            >
              Back to Login
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface p-4">
      <div className="w-full max-w-md bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-xl p-8 space-y-6">
        <div className="text-center space-y-2">
          <div className="inline-flex w-12 h-12 rounded-2xl bg-primary-container text-on-primary items-center justify-center font-headline font-bold text-2xl shadow-sm mb-1">
            R
          </div>
          <h1 className="font-headline text-2xl font-bold tracking-tight text-on-surface">
            Join {preview?.workspace_name}
          </h1>
          <p className="text-sm text-on-surface-variant">
            You were invited as an{" "}
            <span className="font-semibold text-primary-container">
              {preview?.role}
            </span>{" "}
            ({preview?.email})
          </p>
        </div>

        {submitError && (
          <div className="p-3.5 rounded-xl bg-error-container text-on-error-container text-xs font-medium border border-error/20 flex items-center gap-2">
            <span className="material-symbols-outlined text-[18px]">
              warning
            </span>
            <span>{submitError}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1.5">
              Your Full Name
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Vikram Agent"
              className="w-full px-4 py-2.5 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-2 focus:ring-primary-container transition-all"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1.5">
              Set Your Password
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              className="w-full px-4 py-2.5 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-2 focus:ring-primary-container transition-all"
            />
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full py-3 px-4 rounded-xl bg-primary-container text-on-primary font-headline text-sm font-semibold shadow-sm hover:bg-primary transition-all disabled:opacity-50 cursor-pointer"
          >
            {isSubmitting ? "Activating account..." : "Accept & Join Agency"}
          </button>
        </form>
      </div>
    </div>
  );
}
