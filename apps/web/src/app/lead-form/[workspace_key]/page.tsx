"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { apiClient } from "@/lib/api-client";

interface FormMetadata {
  agency_name: string;
  city: string;
  webhook_url: string;
  localities: string[];
}

export default function HostedLeadFormPage() {
  const params = useParams();
  const workspaceKey = params.workspace_key as string;

  const [meta, setMeta] = useState<FormMetadata | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [locality, setLocality] = useState("");
  const [budget, setBudget] = useState("");
  const [bhk, setBhk] = useState("3");
  const [message, setMessage] = useState("");
  const [whatsappConsent, setWhatsappConsent] = useState(false);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  useEffect(() => {
    async function loadMeta() {
      try {
        const data = await apiClient<FormMetadata>(`/forms/${workspaceKey}`);
        setMeta(data);
        if (data.localities.length > 0) {
          setLocality(data.localities[0]);
        }
      } catch (err: any) {
        setError(err.message || "Unable to load inquiry form.");
      } finally {
        setIsLoading(false);
      }
    }
    if (workspaceKey) {
      loadMeta();
    }
  }, [workspaceKey]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setError(null);

    try {
      await apiClient(`/webhooks/leads/${workspaceKey}`, {
        method: "POST",
        body: JSON.stringify({
          name,
          phone,
          email: email || undefined,
          locality,
          budget: budget || undefined,
          bhk,
          message,
          source: "Hosted Landing Form",
          whatsapp_consent: whatsappConsent,
        }),
      });
      setSubmitted(true);
    } catch (err: any) {
      setError(err.message || "Failed to submit inquiry.");
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-surface p-4">
        <div className="flex flex-col items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-primary-container text-on-primary flex items-center justify-center font-headline font-bold text-xl animate-pulse">
            R
          </div>
          <p className="text-xs text-on-surface-variant font-medium">
            Loading property inquiry form...
          </p>
        </div>
      </div>
    );
  }

  if (submitted) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-surface p-4">
        <div className="w-full max-w-md bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-xl p-8 text-center space-y-4">
          <div className="w-14 h-14 rounded-full bg-primary-container text-on-primary flex items-center justify-center mx-auto shadow-md">
            <span className="material-symbols-outlined text-[32px]">check</span>
          </div>
          <h2 className="font-headline text-2xl font-bold text-on-surface">
            Inquiry Received!
          </h2>
          <p className="text-sm text-on-surface-variant">
            Thank you, <strong className="text-on-surface">{name}</strong>. An advisor from{" "}
            <strong className="text-primary-container">{meta?.agency_name}</strong> will connect with you on WhatsApp shortly.
          </p>
          <div className="pt-2">
            <button
              onClick={() => {
                setSubmitted(false);
                setName("");
                setPhone("");
                setMessage("");
              }}
              className="text-xs text-primary font-bold hover:underline"
            >
              Submit another inquiry
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface p-4">
      <div className="w-full max-w-md bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-xl p-8 space-y-6">
        <div className="text-center space-y-1.5">
          <div className="inline-flex w-10 h-10 rounded-xl bg-primary-container text-on-primary items-center justify-center font-headline font-bold text-xl shadow-sm mb-1">
            R
          </div>
          <h1 className="font-headline text-2xl font-bold text-on-surface">
            Property Inquiry
          </h1>
          <p className="text-xs text-on-surface-variant">
            Verified Brokerage: <strong className="text-primary">{meta?.agency_name}</strong> ({meta?.city})
          </p>
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-error-container text-on-error-container text-xs">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1">
              Your Name *
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Priya Sharma"
              className="w-full px-3.5 py-2.5 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1">
              WhatsApp Mobile Number *
            </label>
            <input
              type="tel"
              required
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="+91 98290 12345"
              className="w-full px-3.5 py-2.5 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1">
                Preferred Locality
              </label>
              <select
                value={locality}
                onChange={(e) => setLocality(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-xs outline-none focus:ring-1 focus:ring-primary-container"
              >
                {meta?.localities.map((loc) => (
                  <option key={loc} value={loc}>
                    {loc}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1">
                BHK Type
              </label>
              <select
                value={bhk}
                onChange={(e) => setBhk(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-xs outline-none focus:ring-1 focus:ring-primary-container"
              >
                <option value="1">1 BHK</option>
                <option value="2">2 BHK</option>
                <option value="3">3 BHK</option>
                <option value="4">4 BHK</option>
                <option value="5">Villa / Penthouse</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1">
              Budget (₹ INR)
            </label>
            <input
              type="number"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              placeholder="e.g. 8500000"
              className="w-full px-3.5 py-2.5 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-sm outline-none focus:ring-1 focus:ring-primary-container"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1">
              Specific Requirements or Message
            </label>
            <textarea
              rows={2}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="e.g. Prefer gated highrise with park view..."
              className="w-full px-3.5 py-2 rounded-xl border border-outline-variant/40 bg-surface-container-low text-on-surface text-xs outline-none focus:ring-1 focus:ring-primary-container resize-none"
            />
          </div>

          <label className="flex items-start gap-2 text-xs text-on-surface-variant">
            <input type="checkbox" checked={whatsappConsent} onChange={(event) => setWhatsappConsent(event.target.checked)} className="mt-0.5 accent-primary" />
            <span>I agree to receive WhatsApp messages about this inquiry. I can opt out at any time.</span>
          </label>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full py-3 px-4 rounded-xl bg-primary-container text-on-primary font-headline text-sm font-semibold shadow-md hover:bg-primary transition-all disabled:opacity-50 cursor-pointer"
          >
            {isSubmitting ? "Submitting..." : "Send Property Inquiry"}
          </button>
        </form>
      </div>
    </div>
  );
}
