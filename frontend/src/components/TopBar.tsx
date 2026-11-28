import { useState } from "react";
import type { Me } from "@/core/api/types";
import { ROLE_LABELS } from "@/core/domain/labels";
import { IconChevron, IconMenu, IconUser } from "./Icons";

/** Official FN Brno logo (frontend/public/logo.png). Text placeholder only if it fails. */
function Logo() {
  const [failed, setFailed] = useState(false);
  if (failed) {
    return <span className="text-sm font-extrabold uppercase leading-tight tracking-wide text-primary">Fakultní nemocnice Brno</span>;
  }
  return <img src="/logo.png" alt="Fakultní nemocnice Brno" className="h-10 w-auto" onError={() => setFailed(true)} />;
}

export function TopBar({
  user, onLogout, onMenu, showMenuButton, onImport, onStats, onHome,
}: {
  user: Me; onLogout: () => void; onMenu?: () => void; showMenuButton: boolean; onImport?: () => void;
  onStats?: () => void; onHome?: () => void;
}) {
  const [open, setOpen] = useState(false);
  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-surface-border bg-surface px-3 md:px-6">
      <div className="flex items-center gap-3">
        {showMenuButton && (
          <button type="button" aria-label="Otevřít seznam pacientů" className="rounded p-2 text-primary md:hidden" onClick={onMenu}>
            <IconMenu />
          </button>
        )}
        <Logo />
      </div>
      <div className="relative">
        <button type="button" className="flex items-center gap-2 rounded-lg px-2 py-1 text-primary hover:bg-surface-muted"
          aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
          <IconUser width="1.6em" height="1.6em" />
          <span className="hidden text-sm font-bold sm:inline">{user.display_name}</span>
          <IconChevron open={open} />
        </button>
        {open && (
          <div role="menu" className="absolute right-0 mt-1 w-56 rounded-lg border border-surface-border bg-surface p-1 shadow-lg">
            <div className="px-3 py-2 text-xs text-ink-muted">{user.display_name} · {ROLE_LABELS[user.role]}</div>
            {onStats && onHome && (
              <button role="menuitem" type="button" className="w-full rounded px-3 py-2 text-left text-sm hover:bg-surface-muted"
                onClick={() => { setOpen(false); onHome(); }}>Pacienti</button>
            )}
            {onStats && (
              <button role="menuitem" type="button" className="w-full rounded px-3 py-2 text-left text-sm hover:bg-surface-muted"
                onClick={() => { setOpen(false); onStats(); }}>Statistiky (vedení)</button>
            )}
            {onImport && (
              <button role="menuitem" type="button" className="w-full rounded px-3 py-2 text-left text-sm hover:bg-surface-muted"
                onClick={() => { setOpen(false); onImport(); }}>Importovat XML</button>
            )}
            <button role="menuitem" type="button" className="w-full rounded px-3 py-2 text-left text-sm hover:bg-surface-muted"
              onClick={() => { setOpen(false); onLogout(); }}>Odhlásit</button>
          </div>
        )}
      </div>
    </header>
  );
}
