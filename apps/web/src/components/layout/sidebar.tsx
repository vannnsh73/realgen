"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";

const navItems = [
  { href: "/", label: "Today", icon: "dashboard" },
  { href: "/leads", label: "Leads", icon: "filter_alt" },
  { href: "/inbox", label: "Inbox", icon: "chat" },
  { href: "/properties", label: "Properties", icon: "domain" },
  { href: "/site-visits", label: "Site Visits", icon: "calendar_month" },
  { href: "/reports", label: "Reports", icon: "bar_chart" },
];

export function Sidebar() {
  const pathname = usePathname();
  const { workspace } = useAuth();

  return (
    <aside className="fixed left-0 top-0 h-screen w-64 bg-surface-container-lowest border-r border-outline-variant/30 z-50 flex flex-col justify-between">
      <div className="flex flex-col">
        {/* Brand Header */}
        <div className="h-16 px-space-lg flex items-center justify-between border-b border-outline-variant/20">
          <div className="flex items-center gap-space-sm">
            <div className="w-8 h-8 rounded-lg bg-primary-container text-on-primary flex items-center justify-center font-headline font-bold text-lg">
              R
            </div>
            <span className="font-headline text-lg tracking-tight text-primary font-bold">
              RealGen
            </span>
          </div>
          <span className="text-[10px] uppercase tracking-wider px-2 py-0.5 rounded bg-surface-container-low text-primary-container font-semibold">
            IN CRM
          </span>
        </div>

        {/* Navigation Items */}
        <nav className="flex flex-col gap-1 px-3 pt-4">
          {navItems.map((item) => {
            const isActive = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center justify-between px-space-md py-2.5 rounded-xl transition-all font-body text-sm ${
                  isActive
                    ? "bg-primary-container text-on-primary font-medium shadow-sm"
                    : "text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface"
                }`}
              >
                <div className="flex items-center gap-3">
                  <span className="material-symbols-outlined text-[20px]">
                    {item.icon}
                  </span>
                  <span>{item.label}</span>
                </div>
              </Link>
            );
          })}
        </nav>
      </div>

      {/* Bottom Section */}
      <div className="p-3 border-t border-outline-variant/20 flex flex-col gap-2">
        <nav>
          <Link
            href="/team"
            className={`flex items-center gap-3 px-space-md py-2.5 rounded-xl text-sm transition-all ${
              pathname === "/team"
                ? "bg-primary-container text-on-primary font-medium shadow-sm"
                : "text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface"
            }`}
          >
            <span className="material-symbols-outlined text-[20px]">
              group
            </span>
            <span>Team &amp; Settings</span>
          </Link>
        </nav>

        {/* Brokerage Context Pill */}
        <div className="flex items-center gap-space-sm px-space-sm py-2 rounded-xl bg-surface-container-low">
          <div className="w-2 h-2 rounded-full bg-secondary-container animate-pulse" />
          <div className="flex flex-col min-w-0">
            <span className="text-[11px] font-semibold text-on-surface truncate">
              {workspace?.name || "Jaipur Brokerage"}
            </span>
            <span className="text-[10px] text-on-surface-variant">
              Vaishali • Mansarovar Sync
            </span>
          </div>
        </div>
      </div>
    </aside>
  );
}
