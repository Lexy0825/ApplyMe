import {
  Building2,
  ClipboardList,
  FileText,
  Menu,
  LogOut,
  Search,
  SlidersHorizontal,
  Tag,
  UserRound,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { cn } from "../lib/cn";
import { FeedbackButton } from "./FeedbackButton";
import { PalettePicker } from "./PalettePicker";
import { Sheet } from "./Sheet";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

const navItems: NavItem[] = [
  { to: "/profilo", label: "Profilo", icon: UserRound },
  { to: "/cv", label: "CV e versioni", icon: FileText },
  { to: "/ricerca", label: "Ricerca annunci", icon: Search },
  { to: "/applicazioni", label: "Applicazioni", icon: ClipboardList },
  { to: "/impostazioni", label: "Impostazioni", icon: SlidersHorizontal },
  { to: "/prezzi", label: "Prezzi e limiti", icon: Tag },
  { to: "/business", label: "Enti e scuole", icon: Building2 },
];

function Account({ onDone }: { onDone?: () => void }) {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();

  function handleSignOut() {
    void signOut();
    onDone?.();
    navigate("/", { replace: true });
  }

  return (
    <div className="border-t border-paper/15 pt-4">
      <p className="truncate px-3 text-[12px] text-paper/60">
        {user?.fullName || user?.email || "Account"}
      </p>
      <button
        type="button"
        onClick={handleSignOut}
        className="mt-2 flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium text-paper/70 transition-colors hover:bg-paper/10 hover:text-paper"
      >
        <LogOut size={16} aria-hidden />
        Esci
      </button>
    </div>
  );
}

function Navigation({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Sezioni principali" className="space-y-0.5">
      {navItems.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          onClick={onNavigate}
          data-tour={`nav-${item.to.slice(1)}`}
          className={({ isActive }) =>
            cn(
              "flex items-center gap-3 rounded-lg px-3 py-2.5 text-[14px] font-medium transition-colors",
              isActive
                ? "bg-pop text-paper"
                : "text-paper/70 hover:bg-paper/10 hover:text-paper",
            )
          }
        >
          <item.icon size={17} aria-hidden />
          <span>{item.label}</span>
        </NavLink>
      ))}
    </nav>
  );
}

/**
 * Primo accesso: senza CV e senza profilo estratto si passa dall'onboarding.
 * Se il backend non risponde non si blocca nulla: la UI mostra i suoi errori.
 */
const ONBOARDING_SKIPPED = "applyme:onboarding-skipped";

function FirstRunRedirect() {
  const [needsOnboarding, setNeedsOnboarding] = useState(false);

  useEffect(() => {
    if (sessionStorage.getItem(ONBOARDING_SKIPPED) === "1") return;
    let alive = true;
    void Promise.all([api.listCvVersions(), api.getProfile()])
      .then(([versions, profile]) => {
        if (!alive) return;
        const hasCv = versions.data.length > 0;
        const hasProfile =
          profile.data.facts.length > 0 || profile.data.headline.trim().length > 0;
        setNeedsOnboarding(!hasCv && !hasProfile);
      })
      .catch(() => {
        /* Nessun redirect: l'utente vede lo stato reale delle pagine. */
      });
    return () => {
      alive = false;
    };
  }, []);

  return needsOnboarding ? <Navigate to="/benvenuto" replace /> : null;
}

export function AppShell() {
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();
  const mainRef = useRef<HTMLElement>(null);
  const firstPath = useRef(location.pathname);

  useEffect(() => {
    if (firstPath.current === location.pathname) return;
    firstPath.current = location.pathname;
    mainRef.current?.focus();
  }, [location.pathname]);

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[232px_minmax(0,1fr)]">
      <FirstRunRedirect />
      <a
        href="#contenuto"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-[60] focus:rounded-[3px] focus:bg-marker focus:px-3 focus:py-2 focus:text-sm focus:font-medium focus:text-ink"
      >
        Vai al contenuto
      </a>

      <aside className="on-dark sticky top-0 hidden h-dvh flex-col justify-between gap-8 overflow-y-auto bg-ink px-3 py-6 lg:flex">
        <div>
          <Link to="/profilo" className="block rounded-[3px] px-3">
            <span className="font-sans text-[24px] font-bold tracking-tight text-paper">ApplyMe<span className="text-marker">.</span></span>
          </Link>
          <div className="mt-7">
            <Navigation />
          </div>
          <PalettePicker className="mt-6 border-t border-paper/10 px-2 pt-5" />
        </div>
        <Account />
      </aside>

      <div className="lg:hidden">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-rule bg-paper px-4">
          <Link to="/profilo" className="flex items-baseline gap-2">
            <span className="font-sans text-[22px] font-bold tracking-tight">ApplyMe<span className="text-marker">.</span></span>
          </Link>
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMenuOpen(true)}
              className="inline-flex size-10 items-center justify-center rounded-lg border border-rule-strong bg-surface"
            >
              <Menu size={17} aria-hidden />
              <span className="sr-only">Apri il menu</span>
            </button>
          </div>
        </header>
        <Sheet open={menuOpen} onClose={() => setMenuOpen(false)} title="Menu principale">
          <Navigation onNavigate={() => setMenuOpen(false)} />
          <PalettePicker className="mt-6 border-t border-paper/10 pt-5" />
          <div className="mt-8">
            <Account onDone={() => setMenuOpen(false)} />
          </div>
        </Sheet>
      </div>

      <main
        ref={mainRef}
        id="contenuto"
        tabIndex={-1}
        className="min-w-0 px-4 py-8 outline-none sm:px-8 lg:px-12 lg:py-12 xl:px-16"
      >
        <div className="mx-auto w-full max-w-[1180px]">
          <Outlet />
          <footer className="mt-12 border-t border-rule pt-5">
            <nav aria-label="Documenti e prezzi">
              <ul className="flex flex-wrap gap-x-5 gap-y-2 text-[12px]">
                <li>
                  <Link to="/prezzi" className="text-ink-soft underline underline-offset-4 hover:text-ink">
                    Prezzi e limiti
                  </Link>
                </li>
                <li>
                  <Link to="/business" className="text-ink-soft underline underline-offset-4 hover:text-ink">
                    Enti e scuole
                  </Link>
                </li>
                <li>
                  <Link to="/privacy" className="text-ink-soft underline underline-offset-4 hover:text-ink">
                    Privacy
                  </Link>
                </li>
                <li>
                  <Link to="/termini" className="text-ink-soft underline underline-offset-4 hover:text-ink">
                    Termini
                  </Link>
                </li>
              </ul>
            </nav>
            <div className="mt-4">
              <FeedbackButton page={location.pathname} />
            </div>
          </footer>
        </div>
      </main>
    </div>
  );
}
