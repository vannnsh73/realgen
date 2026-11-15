"use client";

import { useState } from "react";
import { LeadStatus, useLeadMutations } from "@/hooks/use-leads";

interface AddLeadModalProps {
  isOpen: boolean;
  onClose: () => void;
  defaultStage?: LeadStatus;
}

const JAIPUR_LOCALITIES = [
  "Vaishali Nagar",
  "Mansarovar",
  "Jagatpura",
  "Malviya Nagar",
  "C-Scheme",
  "Ajmer Road",
  "Tonk Road",
  "Bani Park",
  "Civil Lines",
  "Raja Park",
];

export function AddLeadModal({
  isOpen,
  onClose,
  defaultStage = "New",
}: AddLeadModalProps) {
  const { createLead } = useLeadMutations();

  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [locality, setLocality] = useState("Vaishali Nagar");
  const [budget, setBudget] = useState("");
  const [bhk, setBhk] = useState("3");
  const [timeline, setTimeline] = useState("Within 30 days");
  const [source, setSource] = useState("Direct Call");
  const [tags, setTags] = useState("");
  const [status, setStatus] = useState<LeadStatus>(defaultStage);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const budgetVal = budget ? parseFloat(budget) : null;
    const bhkVal = bhk ? parseInt(bhk, 10) : null;
    const tagList = tags
      .split(",")
      .map((tag) => tag.trim())
      .filter(Boolean);

    try {
      await createLead.mutateAsync({
        name,
        phone,
        email: email || undefined,
        source,
        status,
        qualification: {
          budget_min: budgetVal,
          budget_max: budgetVal,
          locality,
          bhk: bhkVal,
          timeline,
          purpose: bhkVal ? "Self Use" : "Investment",
          loan_needed: false,
        },
        tags: tagList,
      });
      onClose();
    } catch (err: any) {
      setError(err.message || "Failed to create lead.");
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-on-surface/40 backdrop-blur-sm p-4 overflow-y-auto">
      <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-xl w-full max-w-lg overflow-hidden my-8">
        <div className="px-6 py-4 border-b border-outline-variant/20 flex items-center justify-between">
          <h3 className="font-headline text-lg font-bold text-on-surface">
            + Quick Add Inbound Lead
          </h3>
          <button
            onClick={onClose}
            className="text-outline hover:text-on-surface text-lg leading-none p-1"
          >
            ✕
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && (
            <div className="p-3 rounded-lg bg-error-container text-on-error-container text-xs">
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-on-surface-variant mb-1 uppercase tracking-wider">
                Full Name *
              </label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Client Name"
                className="w-full px-3.5 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-on-surface-variant mb-1 uppercase tracking-wider">
                Phone Number * (E.164)
              </label>
              <input
                type="tel"
                required
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+91 98290 12345"
                className="w-full px-3.5 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-on-surface-variant mb-1 uppercase tracking-wider">
                Email Address
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="client@gmail.com"
                className="w-full px-3.5 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-on-surface-variant mb-1 uppercase tracking-wider">
                Initial Stage
              </label>
              <select
                value={status}
                onChange={(e) => setStatus(e.target.value as LeadStatus)}
                className="w-full px-3.5 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
              >
                <option value="New">New</option>
                <option value="Contacted">Contacted</option>
                <option value="Qualified">Qualified</option>
                <option value="Site Visit">Site Visit</option>
                <option value="Negotiation">Negotiation</option>
                <option value="Won">Won</option>
                <option value="Lost">Lost</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-on-surface-variant mb-1 uppercase tracking-wider">
                Locality
              </label>
              <select
                value={locality}
                onChange={(e) => setLocality(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
              >
                {JAIPUR_LOCALITIES.map((loc) => (
                  <option key={loc} value={loc}>
                    {loc}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-on-surface-variant mb-1 uppercase tracking-wider">
                Budget (₹ INR)
              </label>
              <input
                type="number"
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                placeholder="e.g. 13500000"
                className="w-full px-3.5 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-on-surface-variant mb-1 uppercase tracking-wider">
                BHK
              </label>
              <select
                value={bhk}
                onChange={(e) => setBhk(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
              >
                <option value="1">1 BHK</option>
                <option value="2">2 BHK</option>
                <option value="3">3 BHK</option>
                <option value="4">4 BHK</option>
                <option value="5">5+ BHK / Villa</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-on-surface-variant mb-1 uppercase tracking-wider">
                Buying Timeline
              </label>
              <select
                value={timeline}
                onChange={(e) => setTimeline(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
              >
                <option value="Within 30 days">Within 30 days (Immediate)</option>
                <option value="1-3 months">1 to 3 months</option>
                <option value="3-6 months">3 to 6 months</option>
                <option value="Exploring">Just Exploring</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-on-surface-variant mb-1 uppercase tracking-wider">
                Lead Source
              </label>
              <select
                value={source}
                onChange={(e) => setSource(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
              >
                <option value="Direct Call">Direct Call / Walk-in</option>
                <option value="WhatsApp Direct">WhatsApp Direct</option>
                <option value="Meta Ads">Meta Lead Ads</option>
                <option value="99acres">99acres Portal</option>
                <option value="MagicBricks">MagicBricks Portal</option>
                <option value="Website Form">Agency Website</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-on-surface-variant mb-1 uppercase tracking-wider">
              Tags (comma separated)
            </label>
            <input
              type="text"
              value={tags}
              onChange={(e) => setTags(e.target.value)}
              placeholder="e.g. NRI, Ready to move, High Intent"
              className="w-full px-3.5 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
            />
          </div>

          <div className="pt-3 flex items-center justify-end gap-3 border-t border-outline-variant/20">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-sm font-medium text-on-surface-variant hover:bg-surface-container-low transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={createLead.isPending}
              className="px-4 py-2 rounded-xl bg-primary-container text-on-primary text-sm font-semibold hover:bg-primary transition-all disabled:opacity-50 cursor-pointer"
            >
              {createLead.isPending ? "Creating..." : "Add to Pipeline"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
