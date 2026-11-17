import { useEffect, useState } from "react";
import { Cookie } from "lucide-react";
import { Button } from "./Button";

const STORAGE_KEY = "applyme:cookie-consent";
export const COOKIE_CHANGE_EVENT = "applyme:cookie-change";

interface CookieChoice {
  necessary: boolean;
  analytics: boolean;
  marketing: boolean;
  acceptedAt: string;
}

function saveChoice(choice: Omit<CookieChoice, "acceptedAt">): void {
  localStorage.setItem(
    STORAGE_KEY,
    JSON.stringify({ ...choice, acceptedAt: new Date().toISOString() }),
  );
}

export function CookieBanner() {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    try {
      setVisible(!localStorage.getItem(STORAGE_KEY));
    } catch {
      setVisible(true);
    }
  }, []);

  function choose(analytics: boolean, marketing: boolean) {
    try {
      saveChoice({ necessary: true, analytics, marketing });
    } catch {
      // Se lo storage è bloccato il banner resta visibile; nessun crash.
      return;
    }
    setVisible(false);
    window.dispatchEvent(new Event(COOKIE_CHANGE_EVENT));
  }

  if (!visible) return null;

  return (
    <aside
      aria-label="Preferenze cookie"
      className="fixed inset-x-4 bottom-4 z-50 mx-auto max-w-[640px] rounded-2xl border border-rule-strong bg-surface p-4 shadow-[0_20px_60px_-30px_rgba(39,33,59,0.5)] sm:p-5"
    >
      <div className="flex items-start gap-3">
        <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg bg-marker-soft text-ink">
          <Cookie size={16} aria-hidden />
        </span>
        <div className="min-w-0">
          <p className="text-[13px] font-semibold">Cookie e privacy</p>
          <p className="mt-1 text-[12px] leading-relaxed text-ink-soft">
            Usiamo cookie necessari per accesso e sicurezza. Con il tuo consenso possiamo usare
            cookie analitici e di marketing. Puoi cambiare scelta in seguito dalle impostazioni del
            browser.
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button size="sm" onClick={() => choose(true, true)}>
              Accetta tutti
            </Button>
            <Button size="sm" variant="secondary" onClick={() => choose(false, false)}>
              Solo necessari
            </Button>
          </div>
        </div>
      </div>
    </aside>
  );
}

export function readCookieConsent(): CookieChoice | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as CookieChoice) : null;
  } catch {
    return null;
  }
}
