import { ArrowUpRight, LogOut, ShieldCheck } from "lucide-react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";

export function Logo() {
  return (
    <Link to="/" className="logo" aria-label="ApplyMe for Business">
      <span className="logo-word">ApplyMe</span>
      <span className="logo-badge">business</span>
    </Link>
  );
}

export default function AppShell() {
  const { session, signOut } = useAuth();
  const navigate = useNavigate();

  function logout() {
    signOut();
    navigate("/");
  }

  return (
    <div className="app-frame">
      <header className="topbar">
        <Logo />
        <nav className="topnav" aria-label="Navigazione principale">
          <NavLink to="/dashboard">Dashboard</NavLink>
          <NavLink to="/admin">Verifiche</NavLink>
          <Link to="/" className="topnav-external">
            Sito <ArrowUpRight size={13} />
          </Link>
        </nav>
        <div className="account-chip">
          <span title={session?.user.email}>{session?.user.email}</span>
          <button type="button" onClick={logout} className="icon-button" aria-label="Esci">
            <LogOut size={16} />
          </button>
        </div>
      </header>
      <main className="page-shell">
        <Outlet />
      </main>
      <footer className="app-footer">
        <span>ApplyMe for Business</span>
        <span className="footer-note">
          <ShieldCheck size={14} /> Solo profili consensuali. Nessun CV privato in chiaro.
        </span>
      </footer>
    </div>
  );
}
