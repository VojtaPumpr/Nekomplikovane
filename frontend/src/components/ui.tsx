import { useEffect, useRef, type ReactNode } from "react";
import { IconClose } from "./Icons";

export function Card({ children, className = "", ...rest }: { children: ReactNode; className?: string } & React.HTMLAttributes<HTMLElement>) {
  return (
    <section className={`rounded-xl border border-surface-border bg-surface shadow-sm ${className}`} {...rest}>
      {children}
    </section>
  );
}

export function Button({
  variant = "secondary",
  className = "",
  ...rest
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger" | "ghost" }) {
  const styles = {
    primary: "bg-primary text-primary-contrast hover:bg-primary-light",
    secondary: "border border-surface-border bg-surface text-primary hover:bg-surface-muted",
    danger: "border border-complication-certain-border bg-surface text-complication-certain hover:bg-complication-certain-bg",
    ghost: "text-primary hover:bg-surface-muted",
  }[variant];
  return (
    <button
      type="button"
      className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-semibold focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-light disabled:opacity-50 ${styles} ${className}`}
      {...rest}
    />
  );
}

export function Skeleton({ lines = 3, label = "Načítání…" }: { lines?: number; label?: string }) {
  return (
    <div role="status" aria-label={label} className="animate-pulse space-y-2 p-4">
      {Array.from({ length: lines }).map((_, i) => (
        <div key={i} className="h-4 rounded bg-surface-border" style={{ width: `${90 - i * 12}%` }} />
      ))}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 p-4 text-sm text-complication-certain">
      <span>{message ?? "Data se nepodařilo načíst."}</span>
      {onRetry && <Button onClick={onRetry}>Zkusit znovu</Button>}
    </div>
  );
}

export function EmptyState({ children }: { children: ReactNode }) {
  return <p className="p-4 text-sm text-ink-muted">{children}</p>;
}

export function Spinner({ label }: { label: string }) {
  return (
    <div role="status" className="flex items-center gap-2 p-4 text-sm text-ink-muted">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-primary-light border-t-transparent" />
      {label}
    </div>
  );
}

export function Modal({ title, onClose, children, footer }: { title: string; onClose: () => void; children: ReactNode; footer?: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    ref.current?.focus();
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 sm:items-center" onClick={onClose}>
      <div
        ref={ref}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="max-h-[90vh] w-full overflow-y-auto rounded-t-2xl bg-surface p-5 shadow-xl sm:max-w-lg sm:rounded-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-center justify-between gap-4">
          <h2 className="text-lg font-bold text-primary">{title}</h2>
          <button type="button" aria-label="Zavřít" onClick={onClose} className="rounded p-1 hover:bg-surface-muted">
            <IconClose />
          </button>
        </div>
        {children}
        {footer && <div className="mt-5 flex flex-wrap justify-end gap-2">{footer}</div>}
      </div>
    </div>
  );
}

export interface ToastItem {
  id: number;
  text: string;
  actionLabel?: string;
  onAction?: () => void;
}

export function Toasts({ items, onDismiss }: { items: ToastItem[]; onDismiss: (id: number) => void }) {
  return (
    <div className="pointer-events-none fixed bottom-4 left-1/2 z-50 flex w-[min(92vw,28rem)] -translate-x-1/2 flex-col gap-2" aria-live="polite">
      {items.map((t) => (
        <div key={t.id} className="pointer-events-auto flex items-center justify-between gap-3 rounded-lg bg-primary px-4 py-3 text-sm text-primary-contrast shadow-lg">
          <span>{t.text}</span>
          <span className="flex gap-2">
            {t.onAction && (
              <button type="button" className="font-bold underline" onClick={() => { t.onAction?.(); onDismiss(t.id); }}>
                {t.actionLabel ?? "Vrátit"}
              </button>
            )}
            <button type="button" aria-label="Zavřít oznámení" onClick={() => onDismiss(t.id)}>×</button>
          </span>
        </div>
      ))}
    </div>
  );
}
