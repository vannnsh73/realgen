import React from "react";

interface ErrorStateProps {
  title?: string;
  message?: string;
  onRetry?: () => void;
}

export function ErrorState({
  title = "Something went wrong",
  message = "Unable to fetch data from the server. Please check your connection and try again.",
  onRetry,
}: ErrorStateProps) {
  return (
    <div className="flex flex-col items-center justify-center p-8 text-center bg-surface-container-lowest border border-error/30 rounded-xl shadow-sm my-4">
      <div className="w-14 h-14 rounded-full bg-error-container text-error flex items-center justify-center mb-4">
        <span className="material-symbols-outlined text-[28px]">error</span>
      </div>
      <h3 className="text-lg font-headline font-semibold text-on-surface mb-1">
        {title}
      </h3>
      <p className="text-sm text-on-surface-variant max-w-sm mb-6">
        {message}
      </p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="px-4 py-2 bg-primary-container text-on-primary text-sm font-semibold rounded-lg shadow-sm hover:bg-primary transition-colors cursor-pointer"
        >
          Try Again
        </button>
      )}
    </div>
  );
}
