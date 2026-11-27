import { lazy, Suspense, type ReactNode } from "react";
import { Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { CookieBanner } from "./components/CookieBanner";
import { EmptyState } from "./components/EmptyState";
import { TourHost } from "./components/TourHost";
import { useAuth } from "./lib/auth";

const Accedi = lazy(() => import("./pages/Accedi"));
const AnnuncioDettaglio = lazy(() => import("./pages/AnnuncioDettaglio"));
const Benvenuto = lazy(() => import("./pages/Benvenuto"));
const Applicazioni = lazy(() => import("./pages/Applicazioni"));
const CV = lazy(() => import("./pages/CV"));
const ConfermaAccount = lazy(() => import("./pages/ConfermaAccount"));
const ConfermaEmail = lazy(() => import("./pages/ConfermaEmail"));
const Impostazioni = lazy(() => import("./pages/Impostazioni"));
const Iscriviti = lazy(() => import("./pages/Iscriviti"));
const Landing = lazy(() => import("./pages/Landing"));
const Lettera = lazy(() => import("./pages/Lettera"));
const Profilo = lazy(() => import("./pages/Profilo"));
const Ricerca = lazy(() => import("./pages/Ricerca"));
const Tailoring = lazy(() => import("./pages/Tailoring"));

// Pagine pubbliche: prezzi e documenti legali (GDPR, cookie, AI Act).
const Prezzi = lazy(() => import("./pages/Prezzi"));
const Privacy = lazy(() => import("./pages/Privacy"));
const Cookie = lazy(() => import("./pages/Cookie"));
const Termini = lazy(() => import("./pages/Termini"));
const AiAct = lazy(() => import("./pages/AiAct"));

// La build pubblicata su Pages non ha un backend: senza VITE_API_BASE_URL le
// pagine usano i dati demo, e questo banner lo dice invece di fingere.
const DEMO_PREVIEW = import.meta.env.PROD && !import.meta.env.VITE_API_BASE_URL;

function DemoBanner() {
  if (!DEMO_PREVIEW) return null;
  return (
    <div
      className="border-b border-amber-300 bg-amber-50 px-4 py-2 text-center text-xs text-amber-900"
      role="status"
    >
      Anteprima demo — dati di esempio, nessun backend collegato a questa build.
    </div>
  );
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { session } = useAuth();
  const location = useLocation();
  if (!session) return <Navigate to="/accedi" state={{ from: location }} replace />;
  return children;
}

function RouteFallback() {
  return (
    <div className="mx-auto max-w-[1180px] px-4 py-12 text-[13px] text-ink-soft" role="status">
      Caricamento…
    </div>
  );
}

export default function App() {
  return (
    <>
      <Suspense fallback={<RouteFallback />}>
        <Routes>
          <Route index element={<Landing />} />
          <Route path="accedi" element={<Accedi />} />
          <Route path="iscriviti" element={<Iscriviti />} />
          <Route path="conferma-email" element={<ConfermaEmail />} />
          <Route path="auth/conferma" element={<ConfermaAccount />} />
          <Route path="prezzi" element={<Prezzi />} />
          <Route path="privacy" element={<Privacy />} />
          <Route path="cookie" element={<Cookie />} />
          <Route path="termini" element={<Termini />} />
          <Route path="ai-act" element={<AiAct />} />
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
                    <Link
                      to="/profilo"
                      className="inline-flex h-10 items-center justify-center rounded-lg bg-pop px-4 text-sm font-semibold text-white"
                    >
                      Torna al profilo
                    </Link>
                  }
                />
              }
            />
          </Route>
        </Routes>
      </Suspense>
      <DemoBanner />
      <CookieBanner />
      <TourHost />
    </>
  );
}
