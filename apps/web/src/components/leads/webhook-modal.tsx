"use client";

import { useState } from "react";
import { useAuth } from "@/hooks/use-auth";

interface WebhookModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export function WebhookModal({ isOpen, onClose }: WebhookModalProps) {
  const { workspace } = useAuth();
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  if (!isOpen) return null;

  const webhookKey = workspace?.settings?.webhook_key || "demo-key";
  const origin = typeof window !== "undefined" ? window.location.origin : "";
  const webhookUrl = `${origin}/api/v1/webhooks/leads/${webhookKey}`;
  const hostedFormUrl = `${origin}/lead-form/${webhookKey}`;
  const embedCode = `<iframe src="${hostedFormUrl}" width="100%" height="520" frameborder="0" style="border-radius:12px;box-shadow:0 4px 6px -1px rgba(0,0,0,0.1)"></iframe>`;

  const copyText = (text: string, key: string) => {
    navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 3000);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-on-surface/40 backdrop-blur-sm p-4 overflow-y-auto">
      <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-xl w-full max-w-xl overflow-hidden my-8">
        <div className="px-6 py-4 border-b border-outline-variant/20 flex items-center justify-between">
          <h3 className="font-headline text-lg font-bold text-on-surface">
            Lead Intake Webhooks &amp; Forms
          </h3>
          <button
            onClick={onClose}
            className="text-outline hover:text-on-surface text-lg leading-none p-1"
          >
            ✕
          </button>
        </div>

        <div className="p-6 space-y-5">
          {/* Webhook Endpoint */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="text-xs font-semibold uppercase tracking-wider text-on-surface-variant">
                Public Inbound Webhook URL (Meta Ads / Website)
              </label>
              <button
                onClick={() => copyText(webhookUrl, "webhook")}
                className="text-xs text-primary font-bold hover:underline flex items-center gap-1"
              >
                <span className="material-symbols-outlined text-[14px]">
                  {copiedKey === "webhook" ? "check" : "content_copy"}
                </span>
                <span>{copiedKey === "webhook" ? "Copied" : "Copy URL"}</span>
              </button>
            </div>
            <div className="p-2.5 rounded-xl bg-surface-container-low font-mono text-xs text-on-surface break-all border border-outline-variant/30">
              {webhookUrl}
            </div>
            <p className="text-[11px] text-outline">
              Point your Zapier, Make, or Meta Lead Ad webhook here. JSON payload will automatically deduplicate and assign via round-robin.
            </p>
          </div>

          {/* Hosted Landing Form Link */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="text-xs font-semibold uppercase tracking-wider text-on-surface-variant">
                Hosted Lead Landing Page
              </label>
              <a
                href={hostedFormUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="text-xs text-primary font-bold hover:underline flex items-center gap-1"
              >
                <span className="material-symbols-outlined text-[14px]">
                  open_in_new
                </span>
                <span>Open Form</span>
              </a>
            </div>
            <div className="p-2.5 rounded-xl bg-surface-container-low font-mono text-xs text-on-surface break-all border border-outline-variant/30">
              {hostedFormUrl}
            </div>
          </div>

          {/* Embeddable Iframe Snippet */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="text-xs font-semibold uppercase tracking-wider text-on-surface-variant">
                Embeddable Form Snippet (HTML Iframe)
              </label>
              <button
                onClick={() => copyText(embedCode, "embed")}
                className="text-xs text-primary font-bold hover:underline flex items-center gap-1"
              >
                <span className="material-symbols-outlined text-[14px]">
                  {copiedKey === "embed" ? "check" : "content_copy"}
                </span>
                <span>{copiedKey === "embed" ? "Copied" : "Copy Code"}</span>
              </button>
            </div>
            <textarea
              readOnly
              rows={3}
              value={embedCode}
              className="w-full p-2.5 rounded-xl bg-surface-container-low font-mono text-xs text-on-surface border border-outline-variant/30 outline-none resize-none"
            />
            <p className="text-[11px] text-outline">
              Paste this snippet onto your WordPress, Webflow, or custom agency website to capture leads directly into RealGen.
            </p>
          </div>

          <div className="pt-2 flex justify-end">
            <button
              onClick={onClose}
              className="px-4 py-2 rounded-xl bg-surface-container-low hover:bg-surface-container text-on-surface text-sm font-semibold transition-all cursor-pointer"
            >
              Done
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
