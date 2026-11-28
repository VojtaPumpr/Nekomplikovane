import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { LoginForm } from "@/components/LoginForm";
import { useAuth } from "@/hooks/api";

export function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to="/" replace />;
  return (
    <div className="flex min-h-full items-center justify-center p-4">
      <LoginForm busy={busy} error={error} onSubmit={async (l, p) => {
        setBusy(true);
        setError(null);
        try {
          await login(l, p);
          navigate("/");
        } catch (e) {
          setError((e as Error).message);
        } finally {
          setBusy(false);
        }
      }} />
    </div>
  );
}

export function HomePage() {
  const { user } = useAuth();
  if (user?.role === "patient" && user.patient_id) return <Navigate to={`/patients/${user.patient_id}`} replace />;
  if (user?.role === "management") return <Navigate to="/statistiky" replace />;
  return (
    <div className="mx-auto mt-16 max-w-md text-center text-ink-muted">
      <h1 className="mb-2 text-xl font-bold text-primary">Vyberte pacienta</h1>
      <p>Vyhledejte pacienta podle jména, rodného čísla nebo ID, nebo otevřete pacienta ze seznamu Moji pacienti.</p>
    </div>
  );
}
