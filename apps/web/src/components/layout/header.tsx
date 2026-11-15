"use client";

import { useAuth } from "@/hooks/use-auth";

export function Header() {
  const { user, workspace, logout, isLoggingOut } = useAuth();

  return (
    <header className="fixed top-0 left-64 right-0 h-16 bg-surface-container-lowest/90 backdrop-blur-md border-b border-outline-variant/20 z-40 px-space-lg flex items-center justify-between gap-space-md">
      {/* Search Input */}
      <div className="flex-1 max-w-xl">
        <div className="relative flex items-center">
          <span className="material-symbols-outlined absolute left-3 text-on-surface-variant text-[20px]">
            search
          </span>
          <input
            type="text"
            placeholder="Search leads, Jaipur localities, phone numbers, or properties..."
            className="w-full pl-10 pr-4 py-2 bg-surface-container-low text-on-surface placeholder:text-outline text-sm rounded-xl outline-none focus:ring-1 focus:ring-primary-container transition-all"
          />
        </div>
      </div>

      {/* Right Action Icons & Profile */}
      <div className="flex items-center gap-space-md">
        {/* AI Copilot Status */}
        <div className="hidden xl:flex items-center gap-2 px-3 py-1.5 rounded-full bg-surface-container-low border border-outline-variant/30">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary-container opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-primary-container" />
          </span>
          <span className="text-xs text-primary-container font-semibold">
            AI Copilot: Active
          </span>
        </div>

        {/* User Profile & Logout */}
        <div className="flex items-center gap-space-sm pl-2">
          <div className="flex flex-col text-right hidden sm:flex">
            <span className="text-xs font-semibold text-on-surface leading-tight">
              {user?.name || "Broker"}
            </span>
            <span className="text-[10px] text-on-surface-variant">
              {workspace?.name || "Agency"} • {user?.role || "Agent"}
            </span>
          </div>

          <div className="w-9 h-9 rounded-full bg-primary-container text-on-primary flex items-center justify-center font-bold text-sm ring-1 ring-outline-variant/40">
            {user?.name ? user.name.charAt(0).toUpperCase() : "B"}
          </div>

          <button
            onClick={() => logout()}
            disabled={isLoggingOut}
            title="Log out of RealGen"
            className="p-1.5 rounded-lg text-outline hover:text-error hover:bg-error-container/20 transition-all cursor-pointer ml-1"
          >
            <span className="material-symbols-outlined text-[20px]">
              logout
            </span>
          </button>
        </div>
      </div>
    </header>
  );
}
