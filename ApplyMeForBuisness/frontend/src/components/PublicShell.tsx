import { ArrowRight } from "lucide-react";
import { Link, Outlet, useLocation } from "react-router-dom";
import { Logo } from "./AppShell";

export default function PublicShell() {
  const { pathname } = useLocation();
  // La home è a schermo intero: header e footer li disegna la landing stessa.
  if (pathname === "/") return <Outlet />;

  return (
    <div className="public-frame">
      <header className="public-topbar">
        <Logo />
        <nav>
          <Link to="/accedi">Accedi</Link>
          <Link to="/iscriviti" className="button button-small">
            Richiedi accesso <ArrowRight size={14} />
          </Link>
        </nav>
      </header>
      <Outlet />
      <footer className="public-footer">
        <span>ApplyMe for Business</span>
        <span>Matching consensuale · Dati aziendali verificati · Italia</span>
      </footer>
    </div>
  );
}
