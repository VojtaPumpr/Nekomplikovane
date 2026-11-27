import type { PatientSummary } from "@/core/api/types";
import { IconSearch, IconStar, IconUser } from "./Icons";

function PatientRow({
  p, active, onSelect, onToggleFavorite, showStar,
}: { p: PatientSummary; active: boolean; onSelect: () => void; onToggleFavorite?: () => void; showStar: boolean }) {
  return (
    <li className={`flex items-center gap-2 rounded-lg px-2 py-2 ${active ? "bg-primary-light" : "hover:bg-white/10"}`}>
      <button type="button" onClick={onSelect} aria-current={active ? "page" : undefined} className="flex min-w-0 flex-1 items-center gap-2 text-left">
        <IconUser />
        <span className="min-w-0">
          <span className="block truncate text-sm font-bold">{p.name}</span>
          <span className="block truncate text-xs opacity-80">{p.rc ? `RČ: ${p.rc}` : p.case_ids.join(", ")}</span>
        </span>
      </button>
      {showStar && (
        <button type="button" onClick={onToggleFavorite}
          aria-label={p.is_favorite ? `Odebrat ${p.name} z Mých pacientů` : `Přidat ${p.name} do Mých pacientů`}
          aria-pressed={p.is_favorite} className="rounded p-1 text-yellow-300 hover:bg-white/10">
          <IconStar filled={p.is_favorite} />
        </button>
      )}
    </li>
  );
}

export interface SidebarProps {
  query: string;
  onQuery: (q: string) => void;
  results: PatientSummary[] | undefined;
  searching: boolean;
  favorites: PatientSummary[] | undefined;
  showFavorites: boolean;
  activeId?: string;
  onSelect: (id: string) => void;
  onToggleFavorite: (p: PatientSummary, add: boolean) => void;
}

export function Sidebar({ query, onQuery, results, searching, favorites, showFavorites, activeId, onSelect, onToggleFavorite }: SidebarProps) {
  const favIds = new Set((favorites ?? []).map((f) => f.id));
  return (
    <nav aria-label="Pacienti" className="flex h-full flex-col gap-4 overflow-y-auto bg-primary p-3 text-primary-contrast">
      <label className="flex items-center gap-2 rounded-lg bg-surface px-3 py-2 text-ink">
        <IconSearch />
        <input
          type="search"
          value={query}
          onChange={(e) => onQuery(e.target.value)}
          placeholder="Vyhledat pacienta (jméno, RČ nebo ID)"
          aria-label="Vyhledat pacienta (jméno, RČ nebo ID)"
          className="w-full bg-transparent text-sm outline-none placeholder:text-ink-muted"
        />
      </label>
      {query.trim().length >= 2 && (
        <section aria-label="Výsledky hledání">
          {searching && <p className="px-2 text-xs opacity-80">Hledám…</p>}
          {results && results.length === 0 && <p className="px-2 text-xs opacity-80">Nic nenalezeno.</p>}
          <ul className="space-y-1">
            {(results ?? []).map((p) => (
              <PatientRow key={p.id} p={{ ...p, is_favorite: favIds.has(p.id) }} active={p.id === activeId} showStar={showFavorites}
                onSelect={() => onSelect(p.id)} onToggleFavorite={() => onToggleFavorite(p, !favIds.has(p.id))} />
            ))}
          </ul>
        </section>
      )}
      {showFavorites && (
        <section aria-label="Moji pacienti">
          <h2 className="mb-2 flex items-center gap-2 px-1 text-lg font-bold">
            <IconStar filled /> Moji pacienti ({favorites?.length ?? 0})
          </h2>
          <ul className="space-y-1 divide-y divide-white/10">
            {(favorites ?? []).map((p) => (
              <PatientRow key={p.id} p={{ ...p, is_favorite: true }} active={p.id === activeId} showStar
                onSelect={() => onSelect(p.id)} onToggleFavorite={() => onToggleFavorite(p, false)} />
            ))}
          </ul>
        </section>
      )}
    </nav>
  );
}
