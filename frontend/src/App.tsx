import { useState, useEffect, useCallback } from "react";
import { api } from "./api/client";
import { Layout, type AppView } from "./components/Layout";
import { DashboardPage } from "./pages/DashboardPage";
import { CreateResearchPage } from "./pages/CreateResearchPage";
import { ResearchDetailPage, type DetailTab } from "./pages/ResearchDetailPage";
import { HistoryPage } from "./pages/HistoryPage";
import type { HealthResponse, ResearchCreateRequest, ResearchSummaryResponse } from "./types/research";

export function App() {
  const [view, setView] = useState<AppView>("dashboard");
  const [activeResearchId, setActiveResearchId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<DetailTab>("execution");
  const [sessions, setSessions] = useState<ResearchSummaryResponse[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loadingSessions, setLoadingSessions] = useState(true);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const [healthRes, listRes] = await Promise.allSettled([api.getHealth(), api.listResearch()]);
      if (healthRes.status === "fulfilled") {
        setHealth(healthRes.value);
      }
      if (listRes.status === "fulfilled") {
        setSessions(listRes.value);
      }
    } finally {
      setLoadingSessions(false);
    }
  }, []);

  useEffect(() => {
    refreshAll();
    const onFocus = () => {
      api.getHealth().then(setHealth).catch(() => {});
    };
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, [refreshAll]);

  const handleNavigate = (nextView: AppView) => {
    setView(nextView);
    if (nextView === "dashboard" || nextView === "history") {
      refreshAll();
    }
  };

  const handleCreateSubmit = async (payload: ResearchCreateRequest) => {
    setCreating(true);
    setCreateError(null);
    try {
      const created = await api.createResearch(payload);
      setActiveResearchId(created.research_id);
      setActiveTab("execution");
      setView("detail");
      await refreshAll();
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : "Failed to start research session.");
    } finally {
      setCreating(false);
    }
  };

  const handleOpenSession = (researchId: string, tab: DetailTab = "execution") => {
    setActiveResearchId(researchId);
    setActiveTab(tab);
    setView("detail");
  };

  const handleDeleteSession = async (researchId: string) => {
    try {
      await api.deleteResearch(researchId);
      setSessions((prev) => prev.filter((s) => s.research_id !== researchId));
    } catch {
      // ignore error
    }
  };

  return (
    <Layout currentView={view} onNavigate={handleNavigate} health={health}>
      {view === "dashboard" && (
        <DashboardPage
          sessions={sessions}
          health={health}
          loading={loadingSessions}
          onStartNew={() => {
            setCreateError(null);
            setView("create");
          }}
          onOpenSession={handleOpenSession}
        />
      )}

      {view === "create" && (
        <CreateResearchPage
          submitting={creating}
          error={createError}
          onSubmit={handleCreateSubmit}
          onCancel={() => handleNavigate("dashboard")}
        />
      )}

      {view === "history" && (
        <HistoryPage
          sessions={sessions}
          onOpenSession={handleOpenSession}
          onDeleteSession={handleDeleteSession}
        />
      )}

      {view === "detail" && activeResearchId && (
        <ResearchDetailPage
          researchId={activeResearchId}
          initialTab={activeTab}
          onBack={() => handleNavigate("dashboard")}
        />
      )}
    </Layout>
  );
}

export default App;
