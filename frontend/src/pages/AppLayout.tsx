import { useState } from "react";
import { Outlet, useNavigate, useParams } from "react-router-dom";
import { ImportDialog } from "@/components/ImportDialog";
import { Sidebar } from "@/components/Sidebar";
import { TopBar } from "@/components/TopBar";
import { canSeePatients, canSeeStats } from "@/core/domain/stats";
import { useAuth } from "@/hooks/api";
import { useFavorites, useImportFiles, usePatientSearch, useToggleFavorite } from "@/hooks/queries";
import { useToast } from "./toast";

export function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { patientId } = useParams();
  const [query, setQuery] = useState("");
  const [drawer, setDrawer] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const toast = useToast();
  const isDoctor = user?.role === "doctor";
  const showSidebar = user?.role !== "patient" && canSeePatients(user?.role);
  const search = usePatientSearch(showSidebar ? query : "");
  const favorites = useFavorites(isDoctor);
  const toggle = useToggleFavorite();
  const imp = useImportFiles();
  if (!user) return null;

  const sidebar = (
    <Sidebar
      query={query}
      onQuery={setQuery}
      results={search.data}
      searching={search.isFetching}
      favorites={favorites.data}
      showFavorites={isDoctor}
      activeId={patientId}
      onSelect={(id) => { setDrawer(false); navigate(`/patients/${id}`); }}
      onToggleFavorite={(p, add) =>
        toggle.mutate({ patient: p, add }, {
          onSuccess: () => !add && toast({ text: `${p.name} odebrán(a) z Mých pacientů`, actionLabel: "Vrátit", onAction: () => toggle.mutate({ patient: p, add: true }) }),
        })
      }
    />
  );

  return (
    <div className="flex h-full flex-col">
      <TopBar user={user} onLogout={() => { logout(); navigate("/login"); }} showMenuButton={showSidebar} onMenu={() => setDrawer(true)}
        onImport={user.role === "doctor" || user.role === "admin" ? () => setImportOpen(true) : undefined}
        onStats={canSeeStats(user.role) ? () => navigate("/statistiky") : undefined}
        onHome={canSeePatients(user.role) && user.role !== "patient" ? () => navigate("/") : undefined} />
      <div className="flex min-h-0 flex-1">
        {showSidebar && <aside className="hidden w-72 shrink-0 md:block">{sidebar}</aside>}
        {showSidebar && drawer && (
          <div className="fixed inset-0 z-40 md:hidden" onClick={() => setDrawer(false)}>
            <div className="absolute inset-0 bg-black/40" />
            <aside className="relative h-full w-[85vw] max-w-xs" onClick={(e) => e.stopPropagation()}>{sidebar}</aside>
          </div>
        )}
        <main className="min-w-0 flex-1 overflow-y-auto px-3 py-4 md:px-6">
          <Outlet />
        </main>
      </div>
      {importOpen && (
        <ImportDialog onClose={() => { setImportOpen(false); imp.reset(); }} busy={imp.isPending} result={imp.data?.imports}
          error={imp.error ? (imp.error as Error).message : null} onSubmit={(files) => imp.mutate(files)} />
      )}
    </div>
  );
}
