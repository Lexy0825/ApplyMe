import { lazy, Suspense, type ReactNode } from "react";
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { CookieBanner } from "./components/CookieBanner";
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
const NonTrovata = lazy(() => import("./pages/NonTrovata"));
const Profilo = lazy(() => import("./pages/Profilo"));
const Questionario = lazy(() => import("./pages/Questionario"));
const Esercitati = lazy(() => import("./pages/Esercitati"));
const Ricerca = lazy(() => import("./pages/Ricerca"));
const Tailoring = lazy(() => import("./pages/Tailoring"));

// Pagine pubbliche per i visitatori; i prezzi usano lo stesso componente
// anche dentro l'area riservata. I documenti legali restano pubblici.
const Prezzi = lazy(() => import("./pages/Prezzi"));
const Business = lazy(() => import("./pages/Business"));
const Privacy = lazy(() => import("./pages/Privacy"));
const Cookie = lazy(() => import("./pages/Cookie"));
const Termini = lazy(() => import("./pages/Termini"));
const AiAct = lazy(() => import("./pages/AiAct"));

function RequireAuth({ children }: { children: ReactNode }) {
  const { session } = useAuth();
  const location = useLocation();
  if (!session) return <Navigate to="/accedi" state={{ from: location }} replace />;
  return children;
}

/**
 * Prezzi: dentro il layout dell'app per chi ha una sessione, pagina pubblica
 * per chi non è loggato.
 */
function PricingLayout() {
  const { session } = useAuth();
  return session ? <AppShell /> : <Outlet />;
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
          <Route path="business" element={<Business />} />
          {/* Pagina pubblica del questionario: si apre dal link con token. */}
          <Route path="questionario/:token" element={<Questionario />} />
          <Route path="privacy" element={<Privacy />} />
          <Route path="cookie" element={<Cookie />} />
          <Route path="termini" element={<Termini />} />
          <Route path="ai-act" element={<AiAct />} />
          <Route element={<PricingLayout />}>
            <Route path="prezzi" element={<Prezzi />} />
          </Route>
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
            <Route path="esercitati/:jobId" element={<Esercitati />} />
            <Route path="applicazioni" element={<Applicazioni />} />
            <Route path="impostazioni" element={<Impostazioni />} />
          </Route>
          {/* 404 pubblica: stessa pagina per utenti autenticati e visitatori. */}
          <Route path="*" element={<NonTrovata />} />
        </Routes>
      </Suspense>
      <CookieBanner />
      <TourHost />
    </>
  );
}
