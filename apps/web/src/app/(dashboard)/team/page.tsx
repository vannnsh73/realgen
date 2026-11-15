"use client";

import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { useAuth } from "@/hooks/use-auth";
import { useTeam } from "@/hooks/use-team";
import { apiClient } from "@/lib/api-client";

export default function TeamPage() {
  const { user, workspace } = useAuth();
  const queryClient = useQueryClient();
  const {
    members,
    isLoadingMembers,
    membersError,
    invites,
    isLoadingInvites,
    createInvite,
    isCreatingInvite,
  } = useTeam();

  const [email, setEmail] = useState("");
  const [role, setRole] = useState("Agent");
  const [copiedToken, setCopiedToken] = useState<string | null>(null);
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [inviteError, setInviteError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [phoneNumberId, setPhoneNumberId] = useState("");
  const [greetingTemplate, setGreetingTemplate] = useState("");
  const [approvedTemplates, setApprovedTemplates] = useState("");
  const activePhoneNumberId = phoneNumberId || String(workspace?.whatsapp_config?.phone_number_id || "");
  const activeGreetingTemplate = greetingTemplate || String(workspace?.whatsapp_config?.greeting_template || "realgen_greeting");
  const activeApprovedTemplates = approvedTemplates || (workspace?.whatsapp_config?.approved_templates || []).join(", ");
  const saveWhatsApp = useMutation({ mutationFn: () => apiClient("/workspaces/current", { method: "PATCH", body: JSON.stringify({ whatsapp_config: { ...workspace?.whatsapp_config, phone_number_id: activePhoneNumberId.trim(), greeting_template: activeGreetingTemplate.trim(), approved_templates: activeApprovedTemplates.split(",").map((name: string) => name.trim()).filter(Boolean), connected: Boolean(activePhoneNumberId.trim()) } }) }), onSuccess: () => queryClient.invalidateQueries({ queryKey: ["auth", "me"] }) });

  const isOwnerOrAdmin = user?.role === "Owner" || user?.role === "Admin";

  const handleInviteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setInviteError(null);
    setSuccessMessage(null);

    try {
      const invite = await createInvite({ email, role });
      setEmail("");
      setShowInviteModal(false);
      setSuccessMessage(
        `Invite link generated for ${invite.email}! You can copy it below.`
      );
    } catch (err: any) {
      setInviteError(err.message || "Failed to create invite");
    }
  };

  const copyToClipboard = (token: string) => {
    const fullUrl = `${window.location.origin}/invite/${token}`;
    navigator.clipboard.writeText(fullUrl);
    setCopiedToken(token);
    setTimeout(() => setCopiedToken(null), 3000);
  };

  if (membersError) {
    return <ErrorState message={membersError.message} />;
  }

  return (
    <div className="flex flex-col gap-6 max-w-5xl mx-auto">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="font-headline text-2xl font-bold text-on-surface">
            Team &amp; Agency Members
          </h1>
          <p className="text-sm text-on-surface-variant">
            Manage your brokerage team, agents, and active invitations.
          </p>
        </div>

        {isOwnerOrAdmin && (
          <button
            onClick={() => setShowInviteModal(true)}
            className="flex items-center gap-2 px-4 py-2 bg-primary-container text-on-primary text-sm font-semibold rounded-xl shadow-sm hover:bg-primary transition-all cursor-pointer self-start sm:self-auto"
          >
            <span className="material-symbols-outlined text-[18px]">
              person_add
            </span>
            <span>Invite Agent</span>
          </button>
        )}
      </div>

      {successMessage && (
        <div className="p-4 rounded-xl bg-primary-container/10 border border-primary-container/30 text-primary-container text-sm flex items-center justify-between">
          <span>{successMessage}</span>
          <button
            onClick={() => setSuccessMessage(null)}
            className="text-primary font-bold ml-2"
          >
            ✕
          </button>
        </div>
      )}

      {isOwnerOrAdmin && <form onSubmit={(event) => { event.preventDefault(); saveWhatsApp.mutate(); }} className="rounded-2xl border border-outline-variant/30 bg-surface-container-lowest p-5 space-y-3">
        <div><h2 className="font-headline font-bold text-on-surface">WhatsApp Business connection</h2><p className="text-xs text-on-surface-variant">Set the Meta Cloud API phone number ID and approved greeting template. API token stays in server environment variables.</p></div>
        <div className="grid gap-3 sm:grid-cols-2"><input value={activePhoneNumberId} onChange={(event) => setPhoneNumberId(event.target.value)} placeholder="Phone number ID" className="rounded-xl border p-3 text-sm"/><input value={activeGreetingTemplate} onChange={(event) => setGreetingTemplate(event.target.value)} placeholder="Approved greeting template name" className="rounded-xl border p-3 text-sm"/><input value={activeApprovedTemplates} onChange={(event) => setApprovedTemplates(event.target.value)} placeholder="Other approved templates, comma-separated" className="rounded-xl border p-3 text-sm sm:col-span-2"/></div>
        <button disabled={saveWhatsApp.isPending} className="rounded-xl bg-primary-container px-4 py-2 text-sm font-semibold text-on-primary">{saveWhatsApp.isPending ? "Saving…" : "Save WhatsApp setup"}</button>
        {saveWhatsApp.isError && <p role="alert" className="text-xs text-error">Could not save the WhatsApp setup.</p>}
      </form>}

      {/* Members Table */}
      <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-xl shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-outline-variant/20 flex items-center justify-between">
          <h2 className="font-headline text-base font-semibold text-on-surface">
            Active Members ({members.length})
          </h2>
        </div>

        {isLoadingMembers ? (
          <div className="p-6">
            <LoadingSkeleton rows={4} />
          </div>
        ) : members.length === 0 ? (
          <EmptyState
            icon="group"
            title="No team members found"
            description="Invite your first agent to start assigning leads."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-outline-variant/20 text-xs uppercase tracking-wider text-outline bg-surface-container-low/50">
                  <th className="px-6 py-3">Member</th>
                  <th className="px-6 py-3">Role</th>
                  <th className="px-6 py-3">Status</th>
                  <th className="px-6 py-3">Joined</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant/10 text-sm">
                {members.map((member) => (
                  <tr
                    key={member.id}
                    className="hover:bg-surface-container-low/30 transition-colors"
                  >
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-3">
                        <div className="w-9 h-9 rounded-full bg-surface-container-low text-primary-container flex items-center justify-center font-bold text-sm">
                          {member.name.charAt(0).toUpperCase()}
                        </div>
                        <div>
                          <div className="font-medium text-on-surface">
                            {member.name}
                          </div>
                          <div className="text-xs text-on-surface-variant">
                            {member.email}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                          member.role === "Owner"
                            ? "bg-primary-container/10 text-primary-container"
                            : member.role === "Admin"
                            ? "bg-secondary-container/20 text-secondary"
                            : "bg-surface-container-low text-on-surface"
                        }`}
                      >
                        {member.role}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <span className="inline-flex items-center gap-1.5 text-xs text-emerald-600 font-medium">
                        <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                        Active
                      </span>
                    </td>
                    <td className="px-6 py-4 text-xs text-outline">
                      {new Date(member.created_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Pending Invitations Table */}
      {isOwnerOrAdmin && (
        <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-xl shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-outline-variant/20">
            <h2 className="font-headline text-base font-semibold text-on-surface">
              Pending Invitations ({invites.length})
            </h2>
          </div>

          {isLoadingInvites ? (
            <div className="p-6">
              <LoadingSkeleton rows={2} />
            </div>
          ) : invites.length === 0 ? (
            <div className="p-8 text-center text-sm text-outline">
              No pending invitations. All invited agents have joined.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-outline-variant/20 text-xs uppercase tracking-wider text-outline bg-surface-container-low/50">
                    <th className="px-6 py-3">Invited Email</th>
                    <th className="px-6 py-3">Role</th>
                    <th className="px-6 py-3">Expires</th>
                    <th className="px-6 py-3 text-right">Invite Link</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline-variant/10 text-sm">
                  {invites.map((inv) => (
                    <tr
                      key={inv.id}
                      className="hover:bg-surface-container-low/30 transition-colors"
                    >
                      <td className="px-6 py-4 font-medium text-on-surface">
                        {inv.email}
                      </td>
                      <td className="px-6 py-4">
                        <span className="text-xs px-2 py-0.5 rounded bg-surface-container-low text-on-surface-variant font-semibold">
                          {inv.role}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-xs text-outline">
                        {new Date(inv.expires_at).toLocaleDateString()}
                      </td>
                      <td className="px-6 py-4 text-right">
                        <button
                          onClick={() => copyToClipboard(inv.token)}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-surface-container-low hover:bg-surface-container text-primary-container text-xs font-semibold rounded-lg transition-all cursor-pointer"
                        >
                          <span className="material-symbols-outlined text-[16px]">
                            {copiedToken === inv.token ? "check" : "content_copy"}
                          </span>
                          <span>
                            {copiedToken === inv.token ? "Copied!" : "Copy Link"}
                          </span>
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Invite Modal Dialog */}
      {showInviteModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-on-surface/40 backdrop-blur-sm p-4">
          <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-xl shadow-xl w-full max-w-md overflow-hidden animate-in fade-in zoom-in-95 duration-150">
            <div className="px-6 py-4 border-b border-outline-variant/20 flex items-center justify-between">
              <h3 className="font-headline text-lg font-bold text-on-surface">
                Invite New Team Member
              </h3>
              <button
                onClick={() => setShowInviteModal(false)}
                className="text-outline hover:text-on-surface text-lg leading-none p-1"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleInviteSubmit} className="p-6 space-y-4">
              {inviteError && (
                <div className="p-3 rounded-lg bg-error-container text-on-error-container text-xs">
                  {inviteError}
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-on-surface-variant mb-1 uppercase tracking-wider">
                  Agent Email Address
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="agent@jaipurhomes.in"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-on-surface-variant mb-1 uppercase tracking-wider">
                  Role
                </label>
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
                >
                  <option value="Agent">Agent (sees own assigned leads only)</option>
                  <option value="Admin">Admin (manages workspace &amp; all leads)</option>
                </select>
              </div>

              <div className="pt-2 flex items-center justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setShowInviteModal(false)}
                  className="px-4 py-2 rounded-xl text-sm font-medium text-on-surface-variant hover:bg-surface-container-low transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isCreatingInvite}
                  className="px-4 py-2 rounded-xl bg-primary-container text-on-primary text-sm font-semibold hover:bg-primary transition-all disabled:opacity-50 cursor-pointer"
                >
                  {isCreatingInvite ? "Generating..." : "Generate Invite Link"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
