import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { ArrowRight, Check, CircleAlert, LoaderCircle } from "lucide-react";
import { Button } from "../components/Button";
import { Note } from "../components/Note";
import { api, type AnswerResult, type QuestionnaireQuestion } from "../lib/api";

interface PublicQuestionnaire {
  status: string;
  company_name: string;
  job_title: string | null;
  expires_at: string | null;
  questions: QuestionnaireQuestion[];
}

function Feedback({ result }: { result: AnswerResult }) {
  const byId = new Map(result.items.map((item) => [item.question_id, item]));
  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-rule bg-surface p-5">
        <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-ink-soft">
          Risultato
        </p>
        <p className="mt-2 text-[40px] font-semibold leading-none tabular-nums text-ink">
          {result.score}
          <span className="text-[16px] font-normal text-ink-soft">/100</span>
        </p>
        {result.summary ? (
          <p className="mt-3 max-w-[62ch] text-[13.5px] leading-relaxed text-ink-soft">
            {result.summary}
          </p>
        ) : null}
      </div>
      <ul className="space-y-3">
        {result.items.map((item) => {
          const feedback = byId.get(item.question_id) ?? item;
          return (
            <li key={item.question_id} className="rounded-xl border border-rule bg-surface p-4">
              <p className="text-[12px] font-semibold uppercase tracking-[0.14em] text-ink-soft">
                {feedback.correct === true
                  ? "Corretta"
                  : feedback.correct === false
                    ? "Da rivedere"
                    : (feedback.verdict ?? "Valutata")}
              </p>
              <p className="mt-1.5 text-[13.5px] leading-relaxed text-ink">
                {feedback.feedback || "Nessun commento."}
              </p>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export default function Questionario() {
  const { token = "" } = useParams();
  const [data, setData] = useState<PublicQuestionnaire | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<AnswerResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void api
      .getQuestionnaire(token)
      .then((next) => {
        if (active) setData(next);
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "Questionario non trovato.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token]);

  const questions = data?.questions ?? [];
  const complete =
    questions.length > 0 && questions.every((question) => (answers[question.id] ?? "").trim().length > 0);

  async function submit() {
    if (!complete || sending) return;
    setSending(true);
    setError(null);
    try {
      const payload = questions.map((question) => ({
        question_id: question.id,
        value:
          question.kind === "choice"
            ? Number(answers[question.id])
            : (answers[question.id] ?? "").trim(),
      }));
      setResult(await api.submitQuestionnaire(token, payload));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Invio non riuscito.");
    } finally {
      setSending(false);
    }
  }

  return (
    <main className="mx-auto w-full max-w-[760px] px-5 py-10 sm:px-8">
      <p className="font-sans text-[20px] font-bold tracking-tight text-ink">
        ApplyMe<span className="text-pop">.</span>
      </p>

      {loading ? (
        <p className="mt-8 flex items-center gap-2 text-[13px] text-ink-soft" role="status">
          <LoaderCircle size={15} className="animate-spin" aria-hidden /> Carico il questionario…
        </p>
      ) : null}

      {error && !data ? (
        <div className="mt-8">
          <Note tone="error" title="Questionario non disponibile">
            {error}
          </Note>
        </div>
      ) : null}

      {data ? (
        <>
          <header className="mt-8">
            <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-ink-soft">
              Questionario
            </p>
            <h1 className="mt-3 text-[clamp(26px,4vw,38px)] leading-[1.08] tracking-[-0.03em]">
              {data.company_name || "Azienda"}
              {data.job_title ? ` · ${data.job_title}` : ""}
            </h1>
            <p className="mt-3 max-w-[62ch] text-[14px] leading-relaxed text-ink-soft">
              Quattro domande: due a risposta multipla e due aperte, preparate sul tuo CV. Rispondi
              con calma: il link si chiude dopo l&apos;invio.
            </p>
          </header>

          {result ? (
            <div className="mt-8">
              <Feedback result={result} />
            </div>
          ) : (
            <form
              className="mt-8 space-y-6"
              onSubmit={(event) => {
                event.preventDefault();
                void submit();
              }}
            >
              {questions.map((question, index) => (
                <fieldset key={question.id} className="rounded-2xl border border-rule bg-surface p-5">
                  <legend className="px-1 text-[12px] font-semibold uppercase tracking-[0.14em] text-ink-soft">
                    Domanda {index + 1}
                    {question.kind === "open" ? " · aperta" : " · scelta multipla"}
                  </legend>
                  <p className="mt-1 text-[15px] font-medium leading-snug text-ink">
                    {question.prompt}
                  </p>
                  {question.kind === "choice" ? (
                    <div className="mt-3 space-y-2">
                      {(question.options ?? []).map((option, optionIndex) => (
                        <label
                          key={option}
                          className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-rule px-3 py-2 text-[13.5px] text-ink hover:border-ink"
                        >
                          <input
                            type="radio"
                            name={question.id}
                            value={optionIndex}
                            checked={answers[question.id] === String(optionIndex)}
                            onChange={() =>
                              setAnswers((current) => ({
                                ...current,
                                [question.id]: String(optionIndex),
                              }))
                            }
                            className="mt-0.5 size-4 accent-pop"
                          />
                          <span>{option}</span>
                        </label>
                      ))}
                    </div>
                  ) : (
                    <textarea
                      rows={5}
                      value={answers[question.id] ?? ""}
                      onChange={(event) =>
                        setAnswers((current) => ({ ...current, [question.id]: event.target.value }))
                      }
                      placeholder="Scrivi la tua risposta, con un esempio concreto."
                      className="mt-3 w-full rounded-lg border border-rule-strong bg-paper px-3 py-2 text-[13.5px] leading-relaxed placeholder:text-ink-soft/60 focus:border-pop focus:ring-2 focus:ring-pop/15"
                    />
                  )}
                </fieldset>
              ))}

              {error ? (
                <Note tone="error" title="Invio non riuscito">
                  {error}
                </Note>
              ) : null}

              <div className="flex flex-wrap items-center gap-3">
                <Button type="submit" disabled={!complete || sending}>
                  {sending ? "Invio…" : "Invia le risposte"} <ArrowRight size={15} aria-hidden />
                </Button>
                <span className="inline-flex items-center gap-1.5 text-[12px] text-ink-soft">
                  <Check size={13} aria-hidden /> Le risposte arrivano solo all&apos;azienda.
                </span>
              </div>
            </form>
          )}
        </>
      ) : null}

      {!loading && !data && !error ? (
        <p className="mt-8 flex items-center gap-2 text-[13px] text-ink-soft">
          <CircleAlert size={15} aria-hidden /> Link non valido.
        </p>
      ) : null}
    </main>
  );
}
