import React, { useState } from "react";
import { LogOut, Moon, ShieldCheck, Sun } from "lucide-react";
import { useAuth } from "../features/auth/AuthContext";

interface PortalLayoutProps {
  title: string;
  navItems: { label: string; path: string }[];
  children: React.ReactNode;
}

export function PortalLayout({ title, navItems, children }: PortalLayoutProps) {
  const { user, logout } = useAuth();
  const [dark, setDark] = useState(true);

  return (
    <div className={dark ? "dark min-h-screen bg-slate-950 text-slate-100" : "min-h-screen bg-slate-50 text-slate-900"}>
      <div className="flex min-h-screen">
        <aside className="w-64 border-r border-slate-800 bg-slate-900 text-slate-100 p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 mb-6">
              <ShieldCheck className="h-6 w-6 text-blue-400" />
              <div>
                <h1 className="text-lg font-bold tracking-tight">AttendAI</h1>
                <p className="text-xs text-slate-400">{title}</p>
              </div>
            </div>
            <nav className="space-y-1">
              {navItems.map((item) => (
                <div
                  key={item.path}
                  className="rounded-md px-3 py-2 text-sm font-medium bg-blue-600/20 text-blue-300"
                >
                  {item.label}
                </div>
              ))}
            </nav>
          </div>
          <div className="text-xs text-slate-500">AttendAI V3.0.0-alpha.1</div>
        </aside>

        <div className="flex-1 flex flex-col">
          <header className="h-14 border-b border-slate-800/40 px-6 flex items-center justify-between">
            <span className="text-sm font-medium">
              {user?.full_name || user?.username} ({user?.role})
            </span>
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setDark((d) => !d)}
                aria-label="Toggle theme"
                className="rounded-md p-2 hover:bg-slate-800/30"
              >
                {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              </button>
              <button
                type="button"
                onClick={() => void logout()}
                className="inline-flex items-center gap-1.5 rounded-md bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </button>
            </div>
          </header>
          <main className="flex-1 p-6">{children}</main>
        </div>
      </div>
    </div>
  );
}
