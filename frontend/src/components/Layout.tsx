import { ReactNode } from "react";
import { LayoutDashboard, PlusCircle, History, Activity } from "lucide-react";
import type { HealthResponse } from "../types/research";
import { BrandLogo } from "./BrandLogo";

export type AppView = "dashboard" | "create" | "history" | "detail";

interface LayoutProps {
  currentView: AppView;
  onNavigate: (view: AppView) => void;
  health: HealthResponse | null;
  children: ReactNode;
}

export function Layout({ currentView, onNavigate, health, children }: LayoutProps) {
  const navItems: { id: AppView; label: string; icon: typeof LayoutDashboard }[] = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { id: "create", label: "New Research", icon: PlusCircle },
    { id: "history", label: "Research History", icon: History },
  ];

  return (
    <div className="min-h-screen flex bg-slate-50 text-navy-950">
      {/* Left Navigation Sidebar */}
      <aside className="w-64 bg-white border-r border-slate-200 flex flex-col justify-between shrink-0">
        <div>
          <div className="px-5 py-5 border-b border-slate-200 flex items-center gap-3">
            <BrandLogo size={38} className="shrink-0 shadow-sm rounded-lg" />
            <div>
              <div className="text-sm font-semibold tracking-tight text-navy-950">Talent Market Scout</div>
              <div className="text-[11px] text-slate-500">Multi-Agent Intelligence</div>
            </div>
          </div>

          <nav className="p-3 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = currentView === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onNavigate(item.id)}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 text-sm font-medium rounded-md transition-colors ${
                    active
                      ? "bg-blue-50 text-accent-600 border border-blue-200/70"
                      : "text-slate-600 hover:bg-slate-100 hover:text-navy-950 border border-transparent"
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Live System Status Card */}
        <div className="p-4 border-t border-slate-200 bg-slate-50/70">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
              <Activity className="w-3.5 h-3.5 text-accent-600" />
              System Status
            </span>
            <span
              className={`w-2 h-2 rounded-full ${
                health?.status === "ok" ? "bg-emerald-500" : "bg-amber-500"
              }`}
            />
          </div>
          {health ? (
            <div className="space-y-1 text-xs text-slate-600">
              <div className="flex justify-between">
                <span>Database</span>
                <span className="font-medium text-navy-950 capitalize">{health.database}</span>
              </div>
              <div className="flex justify-between">
                <span>LLM Engine</span>
                <span className="font-medium text-navy-950">
                  {health.llm_configured ? `${health.llm_provider} (${health.llm_model})` : "Deterministic Fallback"}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Source Adapters</span>
                <span className="font-medium text-navy-950">{health.sources_count} registered</span>
              </div>
            </div>
          ) : (
            <div className="text-xs text-slate-500">Connecting to backend API...</div>
          )}
        </div>
      </aside>

      {/* Main Content Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        <main className="flex-1 px-6 py-6 lg:px-10 lg:py-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
