import { Database, Terminal } from "lucide-react";

const MIGRATIONS = [
  "0001_business_accounts.sql",
  "0002_candidate_search.sql",
  "0003_business_matching.sql",
  "0004_business_demo_seed.sql",
];

/**
 * Mostrato quando il backend risponde `business_schema_missing`: l'accesso
 * funziona, ma nel progetto Supabase mancano ancora le tabelle del portale.
 */
export default function SchemaNotice() {
  return (
    <section className="narrow-page">
      <div className="page-heading">
        <p className="eyebrow">Configurazione mancante</p>
        <h1>L’accesso funziona, il database business no.</h1>
        <p>
          Il portale ha autenticato il tuo account, ma nel progetto Supabase non esistono ancora
          le tabelle aziendali. Finché non vengono create, dashboard, onboarding e matching non
          possono leggere né salvare dati.
        </p>
      </div>

      <div className="panel">
        <div className="panel-title">
          <Database size={18} />
          <span>Migrazioni da applicare, in questo ordine</span>
        </div>
        <ol className="prose" style={{ paddingLeft: "1.1rem", marginBottom: "1rem" }}>
          {MIGRATIONS.map((file) => (
            <li key={file}>
              <code>ApplyMeForBuisness/supabase/migrations/{file}</code>
            </li>
          ))}
        </ol>
        <div className="notice notice-error">
          <strong>Due strade, stesso risultato</strong>
          <span>
            Supabase → SQL Editor: incolla i quattro file nell’ordine sopra. Oppure metti{" "}
            <code>DATABASE_URL</code> nel <code>.env</code> ed esegui dalla cartella backend{" "}
            <code>uv run python ../ApplyMeForBuisness/scripts/apply_migrations.py</code>.
          </span>
        </div>
        <div className="panel-title">
          <Terminal size={18} />
          <span>Dopo le migrazioni</span>
        </div>
        <p className="prose" style={{ marginBottom: 0 }}>
          Imposta <code>BUSINESS_ADMIN_EMAILS</code> con l’email dell’admin che deve approvare le
          aziende, riavvia il backend business e ricarica questa pagina. La verifica dell’azienda
          resta manuale: l’admin approva dalla sezione <strong>Verifiche</strong>.
        </p>
      </div>
    </section>
  );
}
