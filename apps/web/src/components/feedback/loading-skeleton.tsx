import React from "react";

export function LoadingSkeleton({
  className = "",
  rows = 3,
}: {
  className?: string;
  rows?: number;
}) {
  return (
    <div className={`space-y-3 animate-pulse ${className}`}>
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="h-10 bg-surface-container-low rounded-lg w-full"
        />
      ))}
    </div>
  );
}

export function CardSkeleton() {
  return (
    <div className="p-6 rounded-xl bg-surface-container-lowest border border-outline-variant/30 shadow-sm animate-pulse space-y-4">
      <div className="flex items-center justify-between">
        <div className="h-4 bg-surface-container-low rounded w-1/3" />
        <div className="h-8 w-8 bg-surface-container-low rounded-lg" />
      </div>
      <div className="h-8 bg-surface-container-low rounded w-1/2" />
      <div className="h-4 bg-surface-container-low rounded w-2/3" />
    </div>
  );
}
