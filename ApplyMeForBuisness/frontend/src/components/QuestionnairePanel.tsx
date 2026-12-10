import { useCallback, useEffect, useState } from "react";
import { ArrowRight, Check, Copy, ExternalLink, LoaderCircle } from "lucide-react";
import { createQuestionnaire, listQuestionnaires, type Questionnaire } from "../lib/api";
import type { MatchCandidate } from "../types";

function statusLabel(status: string): string {
  return (
    { sent: "In attesa di risposta", submitted: "Risposto", expired: "Scaduto" }[status] ?? status
  );
}

interface Draft {
  prompt: string;
  options: string[];
  correct: number;
}

const EMPTY: Draft = { prompt: "", options: ["", "", ""], correct: 0 };

function QuestionEditor({
  index,
  draft,
  onChange,
}: {
  index: number;
  draft: Draft;
  onChange: (next: Draft) => void;
}) {
  return (
    <fieldset className="question-editor">
      <legend>Domanda {index + 1} · scelta multipla</legend>
      <input
        value={draft.prompt}
        onChange={(event) => onChange({ ...draft, prompt: event.target.value })}
        placeholder="Es. Quale controllo fai prima di pubblicare una release?"
        aria-label={`Testo della domanda ${index + 1}`}
      />
      {draft.options.map((option, optionIndex) => (
        <label key={optionIndex} className="question-option">
          <input
            type="radio"
            name={`correct-${index}`}
            checked={draft.correct === optionIndex}
            onChange={() => onChange({ ...draft, correct: optionIndex })}
            aria-label={`Opzione ${optionIndex + 1} corretta`}
          />
          <input
            value={option}
            onChange={(event) => {
              const options = [...draft.options];
              options[optionIndex] = event.target.value;
              onChange({ ...draft, options });
            }}
            placeholder={`Opzione ${optionIndex + 1}`}
            aria-label={`Opzione ${optionIndex + 1}`}
          />
        </label>
      ))}
      <p className="quiet small">La radio segna la risposta corretta.</p>
    </fieldset>
  );
}

export default function QuestionnairePanel({
  jobId,
  candidates,
}: {
  jobId: string;
  candidates: MatchCandidate[];
}) {
  const [candidateId, setCandidateId] = useState(candidates[0]?.id ?? "");
  const [drafts, setDrafts] = useState<Draft[]>([EMPTY, EMPTY]);
  const [created, setCreated] = useState<Questionnaire | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [items, setItems] = useState<Questionnaire[]>([]);
  const [listError, setListError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setItems(await listQuestionnaires(jobId));
      setListError(null);
    } catch (cause) {
      setListError(cause instanceof Error ? cause.message : "Elenco non disponibile.");
    }
  }, [jobId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const valid =
    Boolean(candidateId) &&
    drafts.every(
      (draft) =>
        draft.prompt.trim().length >= 8 &&
        draft.options.every((option) => option.trim().length > 0) &&
        new Set(draft.options.map((option) => option.trim().toLowerCase())).size ===
          draft.options.length,
    );

  async function create() {
    if (!valid || busy) return;
    setBusy(true);
    setError(null);
    try {
      const next = await createQuestionnaire({
        job_id: jobId,
        match_candidate_id: candidateId,
        choice_questions: drafts.map((draft) => ({
          prompt: draft.prompt.trim(),
          options: draft.options.map((option) => option.trim()),
          correct_index: draft.correct,
        })),
      });
      setCreated(next);
      void refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Creazione non riuscita.");
    } finally {
      setBusy(false);
    }
  }

  async function copy() {
    if (!created) return;
    try {
      await navigator.clipboard.writeText(created.link);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  return (
    <section className="panel questionnaire-panel">
      <div className="panel-title">
        <span>Questionario per un candidato</span>
      </div>
      <p className="quiet small">
        Due domande a scelta multipla le scrivi tu. Le due domande aperte le prepara ApplyMe dal CV
        del candidato scelto, o dal suo profilo se il CV non c&apos;è. Il candidato risponde da un
        link, senza account.
      </p>

      {created ? (
        <div className="questionnaire-created">
          <p className="eyebrow">Questionario pronto</p>
          <p className="small">
            {created.candidate_ref ? `Candidato ${created.candidate_ref}. ` : ""}
            {created.questions.length} domande. Il link scade il{" "}
            {created.expires_at
              ? new Intl.DateTimeFormat("it-IT", { dateStyle: "medium" }).format(
                  new Date(created.expires_at),
                )
              : "—"}
            .
          </p>
          <div className="questionnaire-link">
            <code>{created.link}</code>
            <button type="button" className="button button-secondary button-small" onClick={() => void copy()}>
              {copied ? <Check size={14} /> : <Copy size={14} />} {copied ? "Copiato" : "Copia link"}
            </button>
          </div>
          <button
            type="button"
            className="text-link"
            onClick={() => {
              setCreated(null);
              setDrafts([EMPTY, EMPTY]);
            }}
          >
            Crea un altro questionario
          </button>
        </div>
      ) : (
        <>
          <label className="field-label" htmlFor="questionnaire-candidate">
            Candidato
          </label>
          <select
            id="questionnaire-candidate"
            value={candidateId}
            onChange={(event) => setCandidateId(event.target.value)}
          >
            {candidates.map((candidate) => (
              <option key={candidate.id} value={candidate.id}>
                #{candidate.rank} · {candidate.candidate_ref} · score {candidate.score.toFixed(0)}
              </option>
            ))}
          </select>

          {drafts.map((draft, index) => (
            <QuestionEditor
              key={index}
              index={index}
              draft={draft}
              onChange={(next) =>
                setDrafts((current) => current.map((item, i) => (i === index ? next : item)))
              }
            />
          ))}

          {error ? <p className="form-error">{error}</p> : null}

          <button
            type="button"
            className="button button-full"
            onClick={() => void create()}
            disabled={!valid || busy}
          >
            {busy ? (
              <>
                <LoaderCircle size={15} className="spin" /> Genero le domande…
              </>
            ) : (
              <>
                Genera questionario <ArrowRight size={15} />
              </>
            )}
          </button>
          <p className="quiet small">
            La generazione usa il modello. Le domande aperte partono dal CV del candidato; se il
            CV non c&apos;è, partono dalle competenze del suo profilo.
          </p>
        </>
      )}

      <div className="questionnaire-list">
        <p className="eyebrow">Questionari di questo annuncio</p>
        {listError ? <p className="form-error">{listError}</p> : null}
        {items.length ? (
          <ul>
            {items.map((item) => (
              <li key={item.id}>
                <div>
                  <strong>{item.candidate_ref || "Candidato"}</strong>
                  <span className="quiet small">
                    {statusLabel(item.status)}
                    {item.score != null ? ` · ${item.score}/100` : ""}
                    {item.created_at
                      ? ` · ${new Intl.DateTimeFormat("it-IT", { dateStyle: "short" }).format(new Date(item.created_at))}`
                      : ""}
                  </span>
                </div>
                <a href={item.link} target="_blank" rel="noreferrer" className="text-link">
                  Apri <ExternalLink size={13} />
                </a>
              </li>
            ))}
          </ul>
        ) : (
          <p className="quiet small">Nessun questionario per questo annuncio.</p>
        )}
      </div>
    </section>
  );
}
