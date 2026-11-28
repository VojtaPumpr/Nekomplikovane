import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "@/hooks/api";
import { Spinner } from "@/components/ui";
import { AppLayout } from "@/pages/AppLayout";
import { HomePage, LoginPage } from "@/pages/LoginPage";
import { MedicationPage } from "@/pages/MedicationPage";
import { PatientPage } from "@/pages/PatientPage";
import { StatsPage } from "@/pages/StatsPage";
import { ToastProvider } from "@/pages/toast";

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, ready } = useAuth();
  if (!ready) return <Spinner label="Načítání…" />;
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export function App() {
  return (
    <ToastProvider>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<RequireAuth><AppLayout /></RequireAuth>}>
          <Route index element={<HomePage />} />
          <Route path="/patients/:patientId" element={<PatientPage />} />
          <Route path="/patients/:patientId/encounters/:encounterId/medication" element={<MedicationPage />} />
          <Route path="/statistiky" element={<StatsPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </ToastProvider>
  );
}
