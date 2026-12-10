import { Badge } from "./Badge";
import { Note } from "./Note";
import {
  USAGE_KINDS,
  USAGE_LABELS,
  findUsage,
  formatResetDate,
  creditsIncluded,
  creditsRemaining,
  dailyRemaining,
  isCreditKind,
  isDailyLimited,
  limitReachedMessage,
  remaining,
  usageAllowsKind,
  usageNoun,
  type UsageItem,
  type UsageKind,
  type UsageResponse,
} from "../lib/usage";

function percent(item: UsageItem): number {
  if (item.limit <= 0) return 0;
  return Math.min(100, Math.round((item.used / item.limit) * 100));
}

/** Barra usato/limite accessibile: il numero è anche nel testo, non solo nel colore. */
export function UsageBar({ item, label }: { item: UsageItem; label: string }) {
  const used = percent(item);
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-[12.5px] font-medium text-ink">{label}</span>
        <span className="text-[12px] tabular-nums text-ink-soft">
          {item.used}/{item.limit}
        </span>
      </div>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={item.limit}
        aria-valuenow={item.used}
        aria-valuetext={`${item.used} di ${item.limit}`}
        className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-rule"
      >
        <div
          className={used >= 100 ? "h-full rounded-full bg-alert" : "h-full rounded-full bg-pop"}
          style={{ width: `${used}%` }}
        />
      </div>
    </div>
  );
}

/**
 * Sezione "Utilizzo" delle Impostazioni: tutte le quote della beta con la data
 * di azzeramento. Se il backend non risponde la sezione lo dice, senza numeri
 * inventati.
 */
export function UsagePanel({
  usage,
  loading,
  error,
}: {
  usage: UsageResponse | null;
  loading: boolean;
  error: string | null;
}) {
  const reset = formatResetDate(usage?.period.resets_at);

  return (
    <section aria-labelledby="usage-title" data-testid="usage-panel">
      <div className="flex flex-wrap items-center gap-3">
        <h2 id="usage-title" className="text-[20px]">
          Utilizzo
        </h2>
        <Badge tone="marker">Beta</Badge>
      </div>
      <p className="mt-2 max-w-[68ch] text-sm leading-relaxed text-ink-soft">
        Il piano beta è gratuito. Profilo, CV adattati e lettere hanno un limite
        mensile{reset ? ` che si azzera il ${reset}` : ""}; ricerca e invio non hanno
        un tetto mensile, solo un limite giornaliero anti-abuso. Quando finisci gli
        utilizzi il pulsante si disattiva e ti diciamo quando riparte.
      </p>

      {loading ? (
        <p className="mt-4 text-[13px] text-ink-soft" role="status">
          Carico gli utilizzi…
        </p>
      ) : null}

      {error && !loading ? (
        <div className="mt-4">
          <Note tone="error" title="Utilizzi non disponibili">
            {error}
          </Note>
        </div>
      ) : null}

      {usage ? (
        <div className="mt-5 space-y-5">
          {usage.credits ? (
            <div data-testid="usage-credits">
              {creditsIncluded(usage) ? (
                <>
                  <UsageBar
                    item={{
                      kind: "tailoring",
                      used: usage.credits.used,
                      limit: usage.credits.limit,
                      daily_used: 0,
                      daily_limit: 0,
                    }}
                    label="Crediti AI (tailoring e lettera)"
                  />
                  <p className="mt-1 text-[11.5px] text-ink-soft">
                    {usage.credits.used} di {usage.credits.limit} usati
                    {formatResetDate(usage.credits.resets_at)
                      ? ` · si azzerano il ${formatResetDate(usage.credits.resets_at)}`
                      : ""}
                    .
                  </p>
                </>
              ) : (
                // Un piano senza crediti non è un pool esaurito: 0 non si azzera.
                <p className="text-[12.5px] leading-relaxed text-ink-soft">
                  <span className="font-medium text-ink">Crediti AI</span>: non inclusi nel
                  tuo piano. CV adattati e lettere richiedono un piano a pagamento;
                  ricerca e invio restano gratuiti.
                </p>
              )}
            </div>
          ) : null}
          <div className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
          {USAGE_KINDS.filter((kind) => !isCreditKind(kind)).map((kind) => {
            const item = findUsage(usage, kind);
            if (!item) return null;
            const daily = isDailyLimited(kind);
            const shown = daily
              ? { ...item, used: item.daily_used, limit: item.daily_limit }
              : item;
            return (
              <div key={kind}>
                <UsageBar item={shown} label={daily ? `${USAGE_LABELS[kind]} (oggi)` : USAGE_LABELS[kind]} />
                {daily ? (
                  <p className="mt-1 text-[11.5px] text-ink-soft">
                    Limite anti-abuso giornaliero: ricerca e invio non consumano crediti.
                  </p>
                ) : item.daily_limit > 0 && item.daily_limit < item.limit ? (
                  <p className="mt-1 text-[11.5px] text-ink-soft">
                    Al giorno: {item.daily_used}/{item.daily_limit}
                  </p>
                ) : null}
              </div>
            );
          })}
          </div>
        </div>
      ) : null}
    </section>
  );
}

/** Riga sintetica nelle pagine operative: quanti utilizzi restano e quando ripartono. */
export function UsageHint({
  usage,
  kind,
}: {
  usage: UsageResponse | null | undefined;
  kind: UsageKind;
}) {
  if (isCreditKind(kind)) {
    // 0 crediti inclusi non è "finito fino al mese prossimo": il piano non li prevede.
    if (creditsIncluded(usage) === false) {
      return (
        <p className="text-[12px] text-ink-soft" data-testid={`usage-hint-${kind}`}>
          Il tuo piano non include crediti AI: {usageNoun(kind, 1)} richiede un piano a
          pagamento. Ricerca e invio restano gratuiti.
        </p>
      );
    }
    const left = creditsRemaining(usage);
    if (left === null) return null;
    const reset = formatResetDate(usage?.credits?.resets_at ?? usage?.period.resets_at);
    return (
      <p className="text-[12px] text-ink-soft" data-testid={`usage-hint-${kind}`}>
        {left > 0 ? (
          <>
            Ti restano <strong className="font-semibold text-ink">{left}</strong> crediti AI
            questo mese{reset ? ` · si azzerano il ${reset}` : ""}.
          </>
        ) : (
          <>
            Nessun credito AI disponibile{reset ? ` fino al ${reset}` : ""}. Ricerca e
            invio restano gratuiti.
          </>
        )}
      </p>
    );
  }
  const item = findUsage(usage, kind);
  if (!item) return null;
  const daily = isDailyLimited(kind);
  const left = daily ? dailyRemaining(item) : remaining(item);
  const reset = formatResetDate(usage?.period.resets_at);
  return (
    <p className="text-[12px] text-ink-soft" data-testid={`usage-hint-${kind}`}>
      {left > 0 ? (
        <>
          Ti restano <strong className="font-semibold text-ink">{left}</strong>{" "}
          {usageNoun(kind, left)} {daily ? "oggi" : "questo mese"}
          {!daily && reset ? ` · si azzera il ${reset}` : ""}.
        </>
      ) : (
        <>
          Nessun utilizzo disponibile{daily ? " fino a domani" : ""}
          {!daily && reset ? ` fino al ${reset}` : ""}.
        </>
      )}
    </p>
  );
}

/** Nota esplicita quando l'operazione è bloccata dal limite. */
export function UsageBlockedNote({
  usage,
  kind,
}: {
  usage: UsageResponse | null | undefined;
  kind: UsageKind;
}) {
  const item = findUsage(usage, kind);
  // Ricerca e invio non hanno un tetto mensile: 0 non significa "esaurito".
  // La stessa regola del pulsante decide se mostrare la nota.
  if (!item || usageAllowsKind(usage, kind)) return null;
  return (
    <Note tone="info" title="Limite della beta raggiunto">
      {limitReachedMessage(kind, item, usage?.period.resets_at, usage?.credits)}
    </Note>
  );
}

/** true/false: se l'operazione può partire secondo le quote. */
export function usageAllows(usage: UsageResponse | null | undefined, kind: UsageKind): boolean {
  return usageAllowsKind(usage, kind);
}
