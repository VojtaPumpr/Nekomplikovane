import { useState } from "react";
import { Button, Card } from "./ui";

export function LoginForm({ onSubmit, error, busy }: { onSubmit: (login: string, password: string) => void; error?: string | null; busy?: boolean }) {
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  return (
    <Card className="w-full max-w-sm p-6">
      <h1 className="mb-1 text-xl font-extrabold text-primary">Komplikace mezi řádky</h1>
      <p className="mb-4 text-sm text-ink-muted">Přihlášení do aplikace</p>
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); onSubmit(login, password); }}>
        <label className="block text-sm font-semibold">Uživatel
          <input className="mt-1 w-full rounded-lg border border-surface-border p-2" autoComplete="username" value={login} onChange={(e) => setLogin(e.target.value)} />
        </label>
        <label className="block text-sm font-semibold">Heslo
          <input type="password" className="mt-1 w-full rounded-lg border border-surface-border p-2" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        {error && <p role="alert" className="text-sm text-complication-certain">{error}</p>}
        <Button type="submit" variant="primary" className="w-full justify-center" disabled={busy}>Přihlásit</Button>
      </form>
    </Card>
  );
}
