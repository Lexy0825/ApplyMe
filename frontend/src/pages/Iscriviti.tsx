import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { AuthFrame } from "../components/AuthFrame";
import { Button } from "../components/Button";
import { Field, inputClass } from "../components/Field";
import { PasswordInput } from "../components/PasswordInput";
import { Note } from "../components/Note";
import { useAuth } from "../lib/auth";
import { fetchCaptcha, type CaptchaChallenge } from "../lib/authClient";
import { LEGAL_VERSION } from "../lib/legal";
import { savePendingSignup } from "../lib/pendingSignup";

export default function Iscriviti() {
  const { session, signUp } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [termsAccepted, setTermsAccepted] = useState(false);
  const [cookieConsent, setCookieConsent] = useState(false);
  const [marketingConsent, setMarketingConsent] = useState(false);
  const [captcha, setCaptcha] = useState<CaptchaChallenge | null>(null);
  const [captchaAnswer, setCaptchaAnswer] = useState("");
  const [captchaLoading, setCaptchaLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function loadCaptcha() {
    setCaptchaLoading(true);
    setCaptchaAnswer("");
    try {
      setCaptcha(await fetchCaptcha());
    } catch (cause) {
      setCaptcha(null);
      setError(cause instanceof Error ? cause.message : "CAPTCHA non disponibile.");
    } finally {
      setCaptchaLoading(false);
    }
  }

  useEffect(() => {
    void loadCaptcha();
  }, []);

  if (session) return <Navigate to="/profilo" replace />;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (!fullName.trim()) {
      setError("Inserisci il tuo nome.");
      return;
    }
    if (password.length < 8) {
      setError("La password deve contenere almeno 8 caratteri.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Le password non coincidono.");
      return;
    }
    if (!termsAccepted) {
      setError("Devi accettare i Termini e l'Informativa privacy per creare un account.");
      return;
    }
    if (!cookieConsent) {
      setError("Devi accettare i cookie necessari per creare un account.");
      return;
    }
    if (!captcha) {
      setError("Rigenera il CAPTCHA prima di continuare.");
      return;
    }
    if (!captchaAnswer.trim()) {
      setError("Rispondi alla verifica di sicurezza.");
      return;
    }

    setSubmitting(true);
    try {
      const pending = await signUp({
        email: email.trim(),
        password,
        fullName: fullName.trim(),
        marketingConsent,
        cookieConsent,
        termsAccepted,
        termsVersion: LEGAL_VERSION,
        captchaToken: captcha.token,
        captchaAnswer: captchaAnswer.trim(),
      });
      savePendingSignup({
        email: pending.email,
        pendingToken: pending.pendingToken,
        emailSent: pending.emailSent,
        createdAt: Date.now(),
      });
      navigate("/conferma-email", {
        replace: true,
        state: {
          email: pending.email,
          emailSent: pending.emailSent,
          message: pending.message,
        },
      });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Registrazione non riuscita.");
      await loadCaptcha();
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthFrame
      eyebrow="Nuovo account"
      title="Inizia da qui."
      description="Crea il tuo spazio ApplyMe: profilo, CV adattati e candidature in un unico posto."
      footer={
        <>
          Hai già un account?{" "}
          <Link to="/accedi" className="font-semibold text-pop underline underline-offset-4">
            Accedi
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <Field label="Nome" htmlFor="signup-name">
          <input
            id="signup-name"
            autoComplete="name"
            required
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            className={inputClass}
            placeholder="Nome e cognome"
          />
        </Field>
        <Field label="Email" htmlFor="signup-email">
          <input
            id="signup-email"
            data-testid="signup-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className={inputClass}
            placeholder="nome@email.it"
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Password" htmlFor="signup-password" hint="Almeno 8 caratteri.">
            <PasswordInput
              id="signup-password"
              autoComplete="new-password"
              required
              minLength={8}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="••••••••"
            />
          </Field>
          <Field label="Conferma password" htmlFor="signup-password-confirm">
            <PasswordInput
              id="signup-password-confirm"
              autoComplete="new-password"
              required
              minLength={8}
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              placeholder="••••••••"
            />
          </Field>
        </div>

        <fieldset className="rounded-xl border border-rule bg-paper/60 p-4">
          <legend className="px-1 text-[12px] font-semibold text-ink-soft">
            Consensi e verifica
          </legend>
          <label className="flex items-start gap-3 text-[12px] leading-relaxed text-ink-soft">
            <input
              type="checkbox"
              required
              checked={termsAccepted}
              onChange={(event) => setTermsAccepted(event.target.checked)}
              className="mt-0.5 size-4 shrink-0 accent-pop"
            />
            <span>
              <strong className="font-semibold text-ink">
                Accetto i Termini di servizio e l&apos;Informativa privacy
              </strong>{" "}
              (<a className="underline underline-offset-4" href="/termini">
                Termini
              </a>
              ,{" "}
              <a className="underline underline-offset-4" href="/privacy">
                Privacy
              </a>
              ). È obbligatorio per creare l&apos;account.
            </span>
          </label>

          <p className="mt-3 rounded-lg bg-paper/80 px-3 py-2.5 text-[12px] leading-relaxed text-ink-soft">
            <strong className="font-semibold text-ink">Come vengono trattati CV e lettere.</strong>{" "}
            Il testo del CV viene inviato a un provider di modelli linguistici esterno per tre
            operazioni: estrazione del profilo, adattamento del CV all&apos;annuncio e stesura
            della lettera. Non inviamo il tuo nome, la tua email o identificativi di account. Ogni
            risultato resta una proposta finché non lo approvi. Dettagli in{" "}
            <a className="underline underline-offset-4" href="/privacy">
              Privacy
            </a>{" "}
            e{" "}
            <a className="underline underline-offset-4" href="/ai-act">
              Trasparenza AI
            </a>
            .
          </p>

          <label className="mt-3 flex items-start gap-3 text-[12px] leading-relaxed text-ink-soft">
            <input
              type="checkbox"
              required
              checked={cookieConsent}
              onChange={(event) => setCookieConsent(event.target.checked)}
              className="mt-0.5 size-4 shrink-0 accent-pop"
            />
            <span>
              Accetto i <strong className="font-semibold text-ink">cookie necessari</strong> per
              autenticazione, sicurezza e funzionamento del servizio. Vedi la{" "}
              <a className="underline underline-offset-4" href="/cookie">
                cookie policy
              </a>
              .
            </span>
          </label>
          <label className="mt-3 flex items-start gap-3 text-[12px] leading-relaxed text-ink-soft">
            <input
              type="checkbox"
              checked={marketingConsent}
              onChange={(event) => setMarketingConsent(event.target.checked)}
              className="mt-0.5 size-4 shrink-0 accent-pop"
            />
            <span>
              Accetto di ricevere <strong className="font-semibold text-ink">email di marketing</strong>{" "}
              e aggiornamenti da ApplyMe. Il consenso è facoltativo e separato dai cookie necessari.
              Vedi l&apos;<a className="underline underline-offset-4" href="/privacy">informativa privacy</a>.
            </span>
          </label>



          <p className="mt-3 text-[11.5px] leading-relaxed text-ink-soft">
            Creando l&apos;account dichiari di avere almeno 18 anni. La casella marketing è
            facoltativa, non preselezionata e non condiziona la creazione dell&apos;account.
          </p>

          <div className="mt-4 border-t border-rule pt-3">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div>
                <p className="text-[12px] font-semibold text-ink">Verifica di sicurezza</p>
                <p className="mt-0.5 text-[12px] text-ink-soft">
                  {captchaLoading ? "Caricamento…" : captcha?.question ?? "CAPTCHA non disponibile."}
                </p>
              </div>
              <button
                type="button"
                onClick={() => void loadCaptcha()}
                disabled={captchaLoading}
                className="text-[12px] font-medium text-pop underline underline-offset-4 disabled:opacity-50"
              >
                Rigenera
              </button>
            </div>
            <input
              aria-label="Risposta alla verifica di sicurezza"
              type="text"
              inputMode="numeric"
              autoComplete="off"
              value={captchaAnswer}
              onChange={(event) => setCaptchaAnswer(event.target.value)}
              disabled={!captcha}
              className={`${inputClass} mt-2 max-w-[140px]`}
              placeholder="Risposta"
            />
          </div>
        </fieldset>

        {error ? (
          <Note tone="error" title="Registrazione non riuscita">
            {error}
          </Note>
        ) : null}

        <Button
          type="submit"
          className="w-full"
          disabled={submitting || captchaLoading || !captcha}
          data-testid="signup-submit"
        >
          {submitting ? "Invio del link…" : "Crea account"}
        </Button>
        <p className="text-[11px] leading-relaxed text-ink-soft">
          Dopo la registrazione riceverai un link: l’account e i consensi saranno attivi solo
          dopo la conferma dell’email. L’opt-in marketing resta facoltativo.
        </p>
      </form>
    </AuthFrame>
  );
}
