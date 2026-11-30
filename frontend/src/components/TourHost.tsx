import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { useAuth } from "../lib/auth";
import {
  getVisitorId,
  hasSeenTour,
  markTourSeen,
  resetTour,
  TOUR_RESTART_EVENT,
} from "../lib/visitor";
import { readCookieConsent, COOKIE_CHANGE_EVENT } from "./CookieBanner";
import { tourToAutoStart, type TourMode } from "../lib/tour";
import { Tour, type TourStep } from "./Tour";

const LANDING_STEPS: TourStep[] = [
  {
    id: "hero",
    title: "Prepara, decidi tu",
    body: "ApplyMe legge il CV, cerca annunci e prepara CV e lettera per una posizione. Nessuna candidatura parte senza il tuo comando.",
    target: '[data-tour="landing-hero"]',
  },
  {
    id: "passi",
    title: "Quattro passaggi",
    body: "Carica il CV, controlla il profilo, scegli un annuncio con il punteggio spiegato, approva le modifiche una per una.",
    target: '[data-tour="landing-passi"]',
  },
  {
    id: "dati",
    title: "I tuoi dati",
    body: "Puoi esportare o cancellare tutto dalle impostazioni. Niente invii automatici e niente scraping aggressivo.",
    target: '[data-tour="landing-dati"]',
  },
];

const APP_STEPS: TourStep[] = [
  {
    id: "nav-profilo",
    title: "Il tuo profilo",
    body: "Da qui gestisci link professionali, CV e informazioni estratte. È il punto di partenza della ricerca.",
    target: '[data-tour="nav-profilo"]',
    route: "/profilo",
  },
  {
    id: "profile-links",
    title: "Portfolio e LinkedIn",
    body: "Aggiungi solo pagine pubbliche: i link vengono validati e aperti in una nuova scheda.",
    target: '[data-tour="profile-links"]',
    route: "/profilo",
  },
  {
    id: "profile-cv",
    title: "Carica il CV",
    body: "Carica un PDF con testo selezionabile. ApplyMe estrae esperienze, competenze e formazione senza farti ricopiare tutto.",
    target: '[data-tour="profile-cv"]',
    route: "/profilo",
  },
  {
    id: "nav-ricerca",
    title: "Cerca annunci",
    body: "La ricerca parte dai filtri proposti dal tuo CV; puoi modificarli e salvarli per la prossima volta.",
    target: '[data-tour="nav-ricerca"]',
    route: "/ricerca",
  },
  {
    id: "search-filters",
    title: "Filtra senza rumore",
    body: "Parole chiave, località, modalità di lavoro e competenze restringono i risultati. Le fonti sono sempre esplicite.",
    target: '[data-tour="search-filters"]',
    route: "/ricerca",
  },
  {
    id: "salary",
    title: "Stima il netto",
    body: "Accanto alla retribuzione minima vedi una stima indicativa del netto mensile su 13 mensilità, non una busta paga.",
    target: '[data-tour="salary"]',
    route: "/ricerca",
  },
  {
    id: "cv-content",
    title: "Versioni del CV",
    body: "Ogni adattamento crea una nuova versione: l’originale resta intatto e puoi approvare solo ciò che vuoi inviare.",
    target: '[data-tour="cv-content"]',
    route: "/cv",
  },
  {
    id: "applications",
    title: "Candidature",
    body: "Qui vedi lo stato, la cronologia e i prossimi passi di ogni candidatura.",
    target: '[data-tour="applications"]',
    route: "/applicazioni",
  },
  {
    id: "settings",
    title: "Impostazioni",
    body: "Puoi riaprire questo tutorial quando vuoi. Da qui esporti i tuoi dati oppure elimini account e documenti.",
    target: '[data-tour="settings"]',
    route: "/impostazioni",
  },
];

export function TourHost() {
  const { session } = useAuth();
  const location = useLocation();
  const [cookieReady, setCookieReady] = useState(() => Boolean(readCookieConsent()));
  // `null` = chiuso: uno stato solo, così non può esistere "aperto senza modalità".
  const [mode, setMode] = useState<TourMode | null>(null);

  // ID anonimo casuale, solo locale: serve a distinguere un browser senza
  // usare IP o MAC (che non sarebbero né affidabili né leciti).
  useEffect(() => {
    getVisitorId();
  }, []);

  useEffect(() => {
    const update = () => setCookieReady(Boolean(readCookieConsent()));
    window.addEventListener(COOKIE_CHANGE_EVENT, update);
    window.addEventListener("storage", update);
    return () => {
      window.removeEventListener(COOKIE_CHANGE_EVENT, update);
      window.removeEventListener("storage", update);
    };
  }, []);

  useEffect(() => {
    if (mode) return;
    const next = tourToAutoStart(
      {
        hasSession: Boolean(session),
        pathname: location.pathname,
        cookieReady,
      },
      hasSeenTour,
    );
    if (next) setMode(next);
  }, [cookieReady, location.pathname, mode, session]);

  useEffect(() => {
    const restart = () => {
      const next: TourMode = session ? "app" : "landing";
      resetTour(next);
      setMode(next);
    };
    window.addEventListener(TOUR_RESTART_EVENT, restart);
    return () => window.removeEventListener(TOUR_RESTART_EVENT, restart);
  }, [session]);

  if (!mode) return null;

  return (
    <Tour
      steps={mode === "app" ? APP_STEPS : LANDING_STEPS}
      onClose={() => {
        markTourSeen(mode);
        setMode(null);
      }}
    />
  );
}
