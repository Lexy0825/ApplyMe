import { useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Button } from "../components/Button";
import { LegalPage } from "../components/LegalPage";
import { Note } from "../components/Note";
import {
  BUSINESS_ELIGIBILITY,
  BUSINESS_INCLUDES,
  BUSINESS_IN_DEVELOPMENT,
  BUSINESS_POSITIONING,
  BUSINESS_TIERS,
  BETA_BANNER,
} from "../config/pricing";
import { api } from "../lib/api";
import { describeFailure } from "../lib/errors";
import { LEGAL_UPDATED, LEGAL_VERSION } from "../lib/legal";

type Status = "idle" | "sending" | "done" | "error";

const ORGANIZATION_TYPES = [
  { value: "university", label: "Università" },
  { value: "its", label: "ITS" },
  { value: "school", label: "Scuola superiore / istituto professionale" },
  { value: "career_service", label: "Career service" },
  { value: "nonprofit", label: "Associazione senza scopo di lucro" },
  { value: "agency", label: "Agenzia per il lavoro autorizzata" },
  { value: "other", label: "Altro ente" },
];

const inputClass =
  "mt-1.5 h-10 w-full rounded-lg border border-rule-strong bg-paper px-3 text-sm placeholder:text-ink-soft/60 focus:border-pop focus:ring-2 focus:ring-pop/15";

export default function Business() {
  const [organization, setOrganization] = useState("");
  const [organizationType, setOrganizationType] = useState("university");
  const [role, setRole] = useState("");
  const [email, setEmail] = useState("");
  const [usersCount, setUsersCount] = useState("100");
  const [authorizationNumber, setAuthorizationNumber] = useState("");
  const [message, setMessage] = useState("");
  const [consent, setConsent] = useState(false);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const inFlight = useRef(false);

  const isAgency = organizationType === "agency";
  const valid =
    organization.trim().length >= 2 &&
    role.trim().length >= 2 &&
    email.trim().length >= 5 &&
    Number(usersCount) >= 1 &&
    message.trim().length >= 10 &&
    consent &&
    (!isAgency || authorizationNumber.trim().length >= 1);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current || !valid) return;
    inFlight.current = true;
    setStatus("sending");
    setError(null);
    try {
      await api.requestBusinessDemo({
        organization: organization.trim(),
        organizationType,
        role: role.trim(),
        email: email.trim(),
        usersCount: Number(usersCount),
        authorizationNumber: authorizationNumber.trim() || undefined,
        message: message.trim(),
        consent,
      });
      setStatus("done");
    } catch (cause) {
      setStatus("error");
      setError(describeFailure(cause, "Non è stato possibile inviare la richiesta. Riprova tra poco."));
    } finally {
      inFlight.current = false;
    }
  }

  return (
    <LegalPage
      title="Enti e scuole"
      updated={LEGAL_UPDATED}
      intro={<>{BETA_BANNER}</>}
    >
      <section aria-labelledby="chi-puo" className="rounded-2xl border border-rule bg-surface p-5">
        <h2 id="chi-puo" className="!mt-0 !text-[16px] !font-semibold">
          Chi può usarlo
        </h2>
        <ul className="mt-3 grid gap-2 text-[13px] leading-snug sm:grid-cols-2">
          {BUSINESS_ELIGIBILITY.map((item) => (
            <li key={item} className="flex gap-2">
              <span aria-hidden className="mt-[7px] size-1.5 shrink-0 rounded-full bg-pop" />
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </section>

      <h2>Cosa ottengono gli enti</h2>
      <ul>
        {BUSINESS_INCLUDES.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
      <p>
        La dashboard mostra solo dati aggregati. Nessun CV individuale è visibile a un ente
        senza il consenso esplicito della persona interessata.
      </p>
      <div className="mt-3 rounded-xl border border-dashed border-rule-strong bg-surface px-4 py-3">
        <p className="text-[12px] font-semibold uppercase tracking-[0.14em] text-ink-soft">
          In sviluppo
        </p>
        <ul className="mt-1.5 space-y-1 text-[12.5px] leading-relaxed text-ink-soft">
          {BUSINESS_IN_DEVELOPMENT.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </div>

      <h2>Prezzi per utenti attivi con licenza</h2>
      <p>
        Il prezzo dipende dagli utenti attivi con licenza, non dal numero di candidati
        raggiunti: non vendiamo candidati.
      </p>
      <div className="overflow-x-auto">
        <table className="min-w-[420px]">
          <thead>
            <tr>
              <th>Utenti attivi</th>
              <th>Prezzo indicativo</th>
              <th>Note</th>
            </tr>
          </thead>
          <tbody>
            {BUSINESS_TIERS.map((tier) => (
              <tr key={tier.users}>
                <td className="text-ink">{tier.users}</td>
                <td>{tier.priceLabel}</td>
                <td>{tier.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-4 rounded-xl border-2 border-ink bg-ink px-4 py-3 text-paper">
        <p className="text-[13px] leading-relaxed">{BUSINESS_POSITIONING}</p>
      </div>

      <h2>Richiedi una demo</h2>
      {status === "done" ? (
        <div data-testid="business-lead-success">
          <Note tone="info" title="Richiesta inviata">
            Grazie. Ti ricontatteremo all&apos;indirizzo indicato. Non è stata creata alcuna
            utenza e non hai inviato dati di studenti o candidati.
          </Note>
        </div>
      ) : (
        <form
          onSubmit={(event) => void submit(event)}
          aria-labelledby="demo-title"
          data-testid="business-lead-form"
          className="rounded-2xl border border-rule bg-surface p-5"
        >
          <h3 id="demo-title" className="!mt-0 !text-[15px] !font-semibold">
            Dati della richiesta
          </h3>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="lead-organization" className="block text-[12px] font-medium text-ink">
                Ente
              </label>
              <input
                id="lead-organization"
                required
                value={organization}
                onChange={(event) => setOrganization(event.target.value)}
                className={inputClass}
                placeholder="Nome dell'ente"
              />
            </div>
            <div>
              <label htmlFor="lead-type" className="block text-[12px] font-medium text-ink">
                Tipo di ente
              </label>
              <select
                id="lead-type"
                value={organizationType}
                onChange={(event) => setOrganizationType(event.target.value)}
                className={inputClass}
              >
                {ORGANIZATION_TYPES.map((type) => (
                  <option key={type.value} value={type.value}>
                    {type.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="lead-role" className="block text-[12px] font-medium text-ink">
                Il tuo ruolo
              </label>
              <input
                id="lead-role"
                required
                value={role}
                onChange={(event) => setRole(event.target.value)}
                className={inputClass}
                placeholder="Es. orientamento"
              />
            </div>
            <div>
              <label htmlFor="lead-email" className="block text-[12px] font-medium text-ink">
                Email di lavoro
              </label>
              <input
                id="lead-email"
                type="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className={inputClass}
                placeholder="nome@ente.it"
              />
            </div>
            <div>
              <label htmlFor="lead-users" className="block text-[12px] font-medium text-ink">
                Utenti da attivare
              </label>
              <input
                id="lead-users"
                type="number"
                min={1}
                max={1000000}
                required
                value={usersCount}
                onChange={(event) => setUsersCount(event.target.value)}
                className={inputClass}
              />
            </div>
            {isAgency ? (
              <div>
                <label htmlFor="lead-authorization" className="block text-[12px] font-medium text-ink">
                  Estremi autorizzazione
                </label>
                <input
                  id="lead-authorization"
                  required
                  value={authorizationNumber}
                  onChange={(event) => setAuthorizationNumber(event.target.value)}
                  className={inputClass}
                  placeholder="Numero e data dell'autorizzazione"
                />
              </div>
            ) : null}
          </div>
          <div className="mt-4">
            <label htmlFor="lead-message" className="block text-[12px] font-medium text-ink">
              Messaggio
            </label>
            <textarea
              id="lead-message"
              required
              rows={4}
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              className="mt-1.5 w-full rounded-lg border border-rule-strong bg-paper px-3 py-2 text-sm placeholder:text-ink-soft/60 focus:border-pop focus:ring-2 focus:ring-pop/15"
              placeholder="Cosa vorresti attivare e per quante persone?"
            />
          </div>
          <div className="mt-3 flex items-start gap-2.5">
            <input
              id="lead-consent"
              type="checkbox"
              checked={consent}
              onChange={(event) => setConsent(event.target.checked)}
              className="mt-0.5 size-4 shrink-0 rounded border-rule-strong accent-pop"
            />
            <label htmlFor="lead-consent" className="text-[12.5px] leading-relaxed text-ink-soft">
              Acconsento al trattamento dei dati di questa richiesta secondo l&apos;
              <Link to="/privacy" className="text-ink underline underline-offset-4">
                informativa privacy
              </Link>
              . Nessun dato di studenti o candidati va inserito in questo modulo.
            </label>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button type="submit" disabled={!valid || status === "sending"}>
              {status === "sending" ? "Invio…" : "Invia richiesta"}
            </Button>
            <span className="text-[12px] text-ink-soft">
              Versione informativa: {LEGAL_VERSION}
            </span>
          </div>
          <div className="mt-3" aria-live="polite">
            {status === "error" && error ? (
              <Note tone="error" title="Invio non riuscito">
                {error}
              </Note>
            ) : null}
          </div>
        </form>
      )}
    </LegalPage>
  );
}
