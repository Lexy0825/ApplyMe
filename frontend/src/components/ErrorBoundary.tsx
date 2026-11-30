import { Component, type ErrorInfo, type ReactNode } from "react";

interface State {
  error: Error | null;
}

/**
 * Error boundary globale: un errore di rendering non deve lasciare la pagina
 * bianca. Il dettaglio tecnico resta in console; all'utente serve una via
 * d'uscita comprensibile.
 */
export class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // Nessun dato personale: solo il messaggio dell'eccezione.
    console.error("applyme_render_error", error.message, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <main className="min-h-dvh bg-paper px-5 py-16 sm:px-8">
        <div className="mx-auto max-w-[560px]">
          <p className="text-[11px] font-semibold uppercase tracking-[0.26em] text-ink-soft">
            ApplyMe
          </p>
          <h1 className="mt-4 font-serif text-[32px] leading-tight tracking-[-0.03em] text-ink sm:text-[38px]">
            Qualcosa si è rotto in questa pagina.
          </h1>
          <p className="mt-4 text-[15px] leading-relaxed text-ink-soft">
            I tuoi dati non sono andati persi: è solo l&apos;interfaccia che non è riuscita a
            disegnare la schermata. Ricarica la pagina; se succede di nuovo, scrivici dalla
            sezione Impostazioni.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="inline-flex h-10 items-center justify-center rounded-lg bg-ink px-4 text-sm font-semibold text-paper"
            >
              Ricarica la pagina
            </button>
            <a
              href="/"
              className="inline-flex h-10 items-center justify-center rounded-lg border border-rule-strong bg-surface px-4 text-sm font-semibold text-ink"
            >
              Torna alla home
            </a>
          </div>
        </div>
      </main>
    );
  }
}
