import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { CookieBanner } from "./components/CookieBanner";
import { EmptyState } from "./components/EmptyState";
import { useAuth } from "./lib/auth";
import Accedi from "./pages/Accedi";
import AnnuncioDettaglio from "./pages/AnnuncioDettaglio";
import Benvenuto from "./pages/Benvenuto";
import Applicazioni from "./pages/Applicazioni";
import CV from "./pages/CV";
import ConfermaAccount from "./pages/ConfermaAccount";
import ConfermaEmail from "./pages/ConfermaEmail";
import Impostazioni from "./pages/Impostazioni";
import Iscriviti from "./pages/Iscriviti";
import Landing from "./pages/Landing";
import Lettera from "./pages/Lettera";
import Profilo from "./pages/Profilo";
import Ricerca from "./pages/Ricerca";
import Tailoring from "./pages/Tailoring";

function RequireAuth({ children }: { children: ReactNode }) {
  const { session } = useAuth();
  const location = useLocation();
  if (!session) return <Navigate to="/accedi" state={{ from: location }} replace />;
  return children;
}

export default function App() {
  return (
    <>
      <Routes>
        <Route index element={<Landing />} />
        <Route path="accedi" element={<Accedi />} />
        <Route path="iscriviti" element={<Iscriviti />} />
        <Route path="conferma-email" element={<ConfermaEmail />} />
        <Route path="auth/conferma" element={<ConfermaAccount />} />
        <Route
          path="benvenuto"
          element={
            <RequireAuth>
              <Benvenuto />
            </RequireAuth>
          }
        />
        <Route
          element={
            <RequireAuth>
              <AppShell />
            </RequireAuth>
          }
        >
          <Route path="profilo" element={<Profilo />} />
          <Route path="cv" element={<CV />} />
          <Route path="ricerca" element={<Ricerca />} />
          <Route path="annunci/:jobId" element={<AnnuncioDettaglio />} />
          <Route path="tailoring/:jobId" element={<Tailoring />} />
          <Route path="lettera/:jobId" element={<Lettera />} />
          <Route path="applicazioni" element={<Applicazioni />} />
          <Route path="impostazioni" element={<Impostazioni />} />
          <Route
            path="*"
            element={
              <EmptyState
                title="Pagina non trovata"
                description="Controlla l’indirizzo oppure torna al tuo profilo."
                action={
                  <a
                    href="/profilo"
                    className="inline-flex h-10 items-center justify-center rounded-lg bg-pop px-4 text-sm font-semibold text-white"
                  >
                    Torna al profilo
                  </a>
                }
              />
            }
          />
        </Route>
      </Routes>
      <CookieBanner />
    </>
  );
}
