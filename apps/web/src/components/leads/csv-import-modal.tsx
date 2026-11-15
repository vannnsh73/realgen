"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

interface CSVImportModalProps {
  isOpen: boolean;
  onClose: () => void;
}

interface ImportResult {
  total_rows_processed: number;
  created: number;
  merged: number;
  errors: string[];
}

export function CSVImportModal({ isOpen, onClose }: CSVImportModalProps) {
  const queryClient = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
      setError(null);
      setResult(null);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Please select a CSV file to upload.");
      return;
    }

    setIsUploading(true);
    setError(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch("/api/v1/leads/import", {
        method: "POST",
        body: formData,
        credentials: "include",
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Failed to import CSV");
      }

      setResult(data);
      queryClient.invalidateQueries({ queryKey: ["leads"] });
    } catch (err: any) {
      setError(err.message || "Error uploading CSV.");
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-on-surface/40 backdrop-blur-sm p-4 overflow-y-auto">
      <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-xl w-full max-w-lg overflow-hidden my-8">
        <div className="px-6 py-4 border-b border-outline-variant/20 flex items-center justify-between">
          <h3 className="font-headline text-lg font-bold text-on-surface">
            Import Leads from CSV
          </h3>
          <button
            onClick={onClose}
            className="text-outline hover:text-on-surface text-lg leading-none p-1"
          >
            ✕
          </button>
        </div>

        <div className="p-6 space-y-4">
          {error && (
            <div className="p-3 rounded-lg bg-error-container text-on-error-container text-xs">
              {error}
            </div>
          )}

          {result ? (
            <div className="space-y-4">
              <div className="p-4 rounded-xl bg-primary-container/10 border border-primary-container/30 text-sm space-y-2">
                <div className="flex items-center gap-2 text-primary font-bold">
                  <span className="material-symbols-outlined text-[20px]">
                    check_circle
                  </span>
                  <span>Import Completed Successfully!</span>
                </div>
                <div className="grid grid-cols-3 gap-2 text-xs pt-1">
                  <div className="p-2 rounded bg-surface-container-lowest text-center">
                    <div className="font-bold text-base text-primary">
                      {result.created}
                    </div>
                    <div className="text-outline">New Leads</div>
                  </div>
                  <div className="p-2 rounded bg-surface-container-lowest text-center">
                    <div className="font-bold text-base text-secondary">
                      {result.merged}
                    </div>
                    <div className="text-outline">Merged Dupes</div>
                  </div>
                  <div className="p-2 rounded bg-surface-container-lowest text-center">
                    <div className="font-bold text-base text-outline">
                      {result.total_rows_processed}
                    </div>
                    <div className="text-outline">Total Processed</div>
                  </div>
                </div>
              </div>

              {result.errors.length > 0 && (
                <div className="p-3 rounded-lg bg-surface-container-low text-xs space-y-1">
                  <span className="font-bold text-outline uppercase tracking-wider text-[10px]">
                    Row Warnings ({result.errors.length}):
                  </span>
                  <ul className="list-disc pl-4 text-on-surface-variant max-h-24 overflow-y-auto">
                    {result.errors.map((err, i) => (
                      <li key={i}>{err}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="pt-2 flex justify-end">
                <button
                  onClick={onClose}
                  className="px-4 py-2 rounded-xl bg-primary-container text-on-primary text-sm font-semibold hover:bg-primary transition-all cursor-pointer"
                >
                  Close &amp; View Pipeline
                </button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleUpload} className="space-y-4">
              <div className="p-4 rounded-xl bg-surface-container-low text-xs text-on-surface-variant space-y-2">
                <span className="font-bold text-on-surface">Supported CSV Columns:</span>
                <p>
                  <code className="text-primary font-bold">Name</code>,{" "}
                  <code className="text-primary font-bold">Phone</code> (or Mobile),{" "}
                  <code className="text-primary font-bold">Email</code>,{" "}
                  <code className="text-primary font-bold">Locality</code>,{" "}
                  <code className="text-primary font-bold">Budget</code>,{" "}
                  <code className="text-primary font-bold">BHK</code>,{" "}
                  <code className="text-primary font-bold">Source</code>,{" "}
                  <code className="text-primary font-bold">Tags</code>.
                </p>
                <p className="text-[11px] text-outline">
                  Duplicate phone numbers are automatically merged to prevent scattered records.
                </p>
              </div>

              <div className="border-2 border-dashed border-outline-variant/60 rounded-xl p-6 text-center hover:border-primary-container transition-colors">
                <input
                  type="file"
                  accept=".csv"
                  onChange={handleFileChange}
                  className="hidden"
                  id="csv-file-input"
                />
                <label
                  htmlFor="csv-file-input"
                  className="flex flex-col items-center gap-2 cursor-pointer"
                >
                  <span className="material-symbols-outlined text-[36px] text-primary-container">
                    cloud_upload
                  </span>
                  <span className="text-sm font-semibold text-on-surface">
                    {file ? file.name : "Click to select or drag CSV file"}
                  </span>
                  <span className="text-xs text-outline">
                    Standard CSV exported from Excel, 99acres or Google Sheets
                  </span>
                </label>
              </div>

              <div className="pt-2 flex items-center justify-end gap-3 border-t border-outline-variant/20">
                <button
                  type="button"
                  onClick={onClose}
                  className="px-4 py-2 rounded-xl text-sm font-medium text-on-surface-variant hover:bg-surface-container-low transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!file || isUploading}
                  className="px-4 py-2 rounded-xl bg-primary-container text-on-primary text-sm font-semibold hover:bg-primary transition-all disabled:opacity-50 cursor-pointer"
                >
                  {isUploading ? "Importing..." : "Start CSV Import"}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
