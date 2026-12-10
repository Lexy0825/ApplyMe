import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, LoaderCircle, RotateCcw } from "lucide-react";
import { Button } from "../components/Button";
import { Note } from "../components/Note";
import { PageHeader } from "../components/PageHeader";
import { api, type AnswerResult, type QuestionnaireQuestion } from "../lib/api";

export default function Esercitati() {
  const { jobId = "" } = useParams();
  const [questions, setQuestions] = useState<QuestionnaireQuestion[]>([]);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<AnswerResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function generate() {
    setLoading(true);
    setError(null);
    setResult(null);
    setAnswers({});
    try {
      const next = await api.startPractice(jobId);
      setQuestions(next.questions);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Non riesco a preparare le domande.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void generate();
    // Una sola generazione per apertura: rigenerare costa un credito.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobId]);

  const complete =
    questions.length > 0 && questions.every((question) => (answers[question.id] ?? "").trim().length > 0);

  async function evaluate() {
    if (!complete || sending) return;
    setSending(true);
    setError(null);
    try {
      const payload = questions.map((question) => ({
        question_id: question.id,
        value: (answers[question.id] ?? "").trim(),
      }));
      setResult(await api.evaluatePractice(questions, payload));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Valutazione non riuscita.");
    } finally {
      setSending(false);
    }
  }

  const feedback = new Map((result?.items ?? []).map((item) => [item.question_id, item]));

  return (
    <>
      <PageHeader
        title="Colloquio di prova"
        description="Quattro domande: due sull'azienda e sull'annuncio, due sulle competenze del tuo CV. Le risposte restano tue."
        actions={
          <Link to={`/lettera/${jobId}`} className="text-[13px] font-medium text-ink-soft underline underline-offset-4 hover:text-ink">
            <ArrowLeft size={14} aria-hidden /> Torna alla lettera
          </Link>
        }
      />

      <div className="max-w-[820px]">
        {loading ? (
          <p className="flex items-center gap-2 text-[13px] text-ink-soft" role="status">
            <LoaderCircle size={15} className="animate-spin" aria-hidden /> Preparo le domande…
          </p>
        ) : null}

        {error ? (
          <div className="mt-4">
            <Note tone="error" title="Esercitazione non disponibile">
              {error}
            </Note>
          </div>
        ) : null}

        {!loading && questions.length ? (
          <form
            className="space-y-5"
            onSubmit={(event) => {
              event.preventDefault();
              void evaluate();
            }}
          >
            {questions.map((question, index) => {
              const item = feedback.get(question.id);
              return (
                <fieldset key={question.id} className="rounded-2xl border border-rule bg-surface p-5">
                  <legend className="px-1 text-[11px] font-semibold uppercase tracking-[0.16em] text-ink-soft">
                    Domanda {index + 1} · {question.skill === "job" ? "azienda e ruolo" : "dal tuo CV"}
                  </legend>
                  <p className="mt-1 text-[15px] font-medium leading-snug text-ink">{question.prompt}</p>
                  <textarea
                    rows={4}
                    value={answers[question.id] ?? ""}
                    onChange={(event) =>
                      setAnswers((current) => ({ ...current, [question.id]: event.target.value }))
                    }
                    disabled={Boolean(result)}
                    placeholder="Rispondi come al colloquio: due o tre frasi con un esempio."
                    className="mt-3 w-full rounded-lg border border-rule-strong bg-paper px-3 py-2 text-[13.5px] leading-relaxed placeholder:text-ink-soft/60 focus:border-pop focus:ring-2 focus:ring-pop/15 disabled:opacity-70"
                  />
                  {item ? (
                    <p className="mt-2 text-[12.5px] leading-relaxed text-ink-soft">
                      <strong className="font-semibold text-ink">{item.verdict ?? "valutata"}:</strong>{" "}
                      {item.feedback}
                    </p>
                  ) : null}
                </fieldset>
              );
            })}

            {result ? (
              <div className="rounded-2xl border border-ink bg-ink p-5 text-paper">
                <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-paper/70">
                  Punteggio
                </p>
                <p className="mt-2 text-[38px] font-semibold leading-none tabular-nums">
                  {result.score}
                  <span className="text-[15px] font-normal text-paper/60">/100</span>
                </p>
                {result.summary ? (
                  <p className="mt-3 max-w-[62ch] text-[13.5px] leading-relaxed text-paper/85">
                    {result.summary}
                  </p>
                ) : null}
              </div>
            ) : null}

            <div className="flex flex-wrap items-center gap-3">
              {result ? (
                <Button type="button" onClick={() => void generate()}>
                  <RotateCcw size={15} aria-hidden /> Nuove domande
                </Button>
              ) : (
                <Button type="submit" disabled={!complete || sending}>
                  {sending ? "Valuto…" : "Valuta le risposte"} <ArrowRight size={15} aria-hidden />
                </Button>
              )}
              <span className="text-[12px] text-ink-soft">
                Ogni esercitazione consuma 1 credito AI.
              </span>
            </div>
          </form>
        ) : null}
      </div>
    </>
  );
}
