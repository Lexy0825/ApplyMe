import { useState } from "react";
import { Link } from "react-router-dom";
import { CvStatusBadge } from "../components/Badge";
import { buttonClass } from "../components/Button";
import { CvSheet } from "../components/CvSheet";
import { EmptyState } from "../components/EmptyState";
import { Note } from "../components/Note";
import { PageHeader } from "../components/PageHeader";
import { SkeletonBlock } from "../components/Skeleton";
import { api } from "../lib/api";
import { formatDate } from "../lib/format";
import useAsync from "../lib/useAsync";
import { cn } from "../lib/cn";

export default function CV() {
  const [reloadToken, setReloadToken] = useState(0);
  const { data: result, loading, error } = useAsync(`cv-versions:${reloadToken}`, () =>
    api.listCvVersions(),
  );
  const [selectedId, setSelectedId] = useState("");
  const [pdfBusy, setPdfBusy] = useState(false);
  const [pdfError, setPdfError] = useState("");
  const [pdfSource, setPdfSource] = useState("");
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [deleteError, setDeleteError] = useState("");

  const versions = result?.data ?? [];
  const source = result?.source ?? "api";
  const selected = versions.find((version) => version.id === selectedId) ?? versions[0] ?? null;

  async function downloadPdf() {
    if (!selected) return;
    setPdfBusy(true);
    setPdfError("");
    setPdfSource("");
    try {
      const source = await api.downloadCvPdf(selected.id, "cv-applyme.pdf");
      setPdfSource(source);
    } catch (cause) {
      setPdfError(cause instanceof Error ? cause.message : "Il PDF non è disponibile.");
    } finally {
      setPdfBusy(false);
    }
  }

  /**
   * Elimina solo la versione aperta: le altre versioni del documento restano.
   * La conferma evita di cancellare per un clic accidentale.
   */
  async function deleteVersion() {
    if (!selected) return;
    if (
      !window.confirm(
        `Eliminare «${selected.label}»? Le altre versioni del CV restano disponibili.`,
      )
    ) {
      return;
    }
    setDeleteBusy(true);
    setDeleteError("");
    try {
      await api.deleteCvVersion(selected.id);
      setSelectedId("");
      setReloadToken((value) => value + 1);
    } catch (cause) {
      setDeleteError(
        cause instanceof Error ? cause.message : "Non è stato possibile eliminare la versione.",
      );
    } finally {
      setDeleteBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="CV e versioni"
        description="Una versione per ogni annuncio, con la possibilità di tornare all'originale. Le modifiche restano separate finché non le approvi."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link to="/profilo" className={buttonClass({ variant: "secondary" })}>
              Carica un CV
            </Link>
          </div>
        }
      />

      {/* Contenitore sempre presente: il tour ha un target anche senza CV. */}
      <div data-tour="cv-content">
        {error ? (
          <Note tone="error" title="Accesso alle versioni non riuscito">
            {error}
          </Note>
        ) : result?.notice && source === "api" ? (
          <div className="mb-6">
            <Note title="Aggiornamento">
              {result.notice}
            </Note>
          </div>
        ) : null}

        {loading ? (
          <div className="grid gap-8 lg:grid-cols-[280px_minmax(0,1fr)]">
            <SkeletonBlock className="h-52 w-full" />
            <SkeletonBlock className="h-[520px] w-full" />
          </div>
        ) : !error && versions.length === 0 ? (
          <EmptyState
            title="Nessun CV importato"
            description="Quando aggiungi un CV, le sue versioni saranno disponibili qui."
            action={
              <Link to="/profilo" className={buttonClass()}>
                Vai al profilo
              </Link>
            }
          />
        ) : selected ? (
          <div className="grid gap-10 lg:grid-cols-[280px_minmax(0,1fr)]">
            <div>
              <h2 className="font-sans text-[13px] font-semibold">Versioni disponibili</h2>
              <p className="mt-1 text-[12px] text-ink-soft">La versione aperta è evidenziata.</p>
              <ul className="mt-4 space-y-2">
                {versions.map((version) => {
                  const active = version.id === selected.id;
                  return (
                    <li key={version.id}>
                      <button
                        type="button"
                        onClick={() => setSelectedId(version.id)}
                        aria-pressed={active}
                        className={cn(
                          "w-full rounded-xl border px-3 py-3 text-left transition-colors",
                          active
                            ? "border-pop bg-pop-soft"
                            : "border-rule bg-surface hover:border-pop/50",
                        )}
                      >
                        <span className="block text-[13px] font-medium">{version.label}</span>
                        <span className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-ink-soft">
                          <span>Versione {version.versionNo}</span>
                          <span>{formatDate(version.createdAt)}</span>
                        </span>
                        <span className="mt-2 block">
                          <CvStatusBadge status={version.status} />
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>

            <div data-tour="cv-preview">
              <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-[22px]">{selected.label}</h2>
                  <p className="mt-1 text-[12px] text-ink-soft">
                    Versione {selected.versionNo}, creata il {formatDate(selected.createdAt)}
                    {selected.approvedAt ? `, approvata il ${formatDate(selected.approvedAt)}` : ""}.
                  </p>
                  {selected.jobId ? (
                    <p className="mt-1 text-[12px] text-ink-soft">
                      Creata dall'annuncio{" "}
                      <Link
                        to={`/annunci/${selected.jobId}`}
                        className="font-medium text-ink underline decoration-rule-strong underline-offset-4 hover:decoration-ink"
                      >
                        «{selected.jobTitle || "annuncio"}»
                      </Link>
                      {selected.jobCompany ? ` — ${selected.jobCompany}` : ""}.
                    </p>
                  ) : null}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void downloadPdf()}
                    disabled={pdfBusy}
                    className={buttonClass({ variant: "secondary", size: "sm" })}
                  >
                    {pdfBusy ? "Preparo il PDF…" : "Scarica PDF"}
                  </button>
                  {selected.jobId ? (
                    <Link
                      to={`/tailoring/${selected.jobId}`}
                      className={buttonClass({ variant: "secondary", size: "sm" })}
                    >
                      Confronta con l'annuncio
                    </Link>
                  ) : null}
                  <button
                    type="button"
                    onClick={() => void deleteVersion()}
                    disabled={deleteBusy}
                    className={buttonClass({ variant: "ghost", size: "sm" })}
                  >
                    {deleteBusy ? "Elimino…" : "Elimina versione"}
                  </button>
                </div>
              </div>

              {pdfError ? (
                <div className="mb-4">
                  <Note tone="error" title="PDF non generato">
                    {pdfError}
                  </Note>
                </div>
              ) : null}

              {deleteError ? (
                <div className="mb-4">
                  <Note tone="error" title="Versione non eliminata">
                    {deleteError}
                  </Note>
                </div>
              ) : null}

              {pdfSource === "pdf_local" ? (
                <div className="mb-4">
                  <Note title="PDF dal renderer interno">
                    Il servizio PDF non era raggiungibile: il documento è stato generato
                    nel backend con lo stesso layout, non è una copia dell'originale.
                  </Note>
                </div>
              ) : null}

              {selected.jobId && selected.status === "pending_review" ? (
                <div className="mb-5">
                  <Note tone="info" title="Questa versione è ancora una bozza">
                    Apri il confronto per accettare o rifiutare ogni modifica. La lettera si può
                    generare solo dopo l'approvazione.
                  </Note>
                </div>
              ) : null}

              {selected.parseMeta?.warnings.length ? (
                <div className="mb-4">
                  <Note title="Note dal parsing">
                    {selected.parseMeta.warnings.slice(0, 3).join(" ")}
                  </Note>
                </div>
              ) : null}

              <div className="rounded-2xl border border-rule bg-paper/70 p-3 sm:p-5">
                <div className="mb-3 flex flex-wrap items-center gap-2 text-[11px] text-ink-soft">
                  <span className="rounded-full border border-rule bg-surface px-2.5 py-1">
                    Documento parsato
                  </span>
                  {selected.parseMeta?.pages ? (
                    <span className="rounded-full border border-rule bg-surface px-2.5 py-1">
                      {selected.parseMeta.pages} pagine
                    </span>
                  ) : null}
                  {selected.parseMeta?.ocrUsed ? (
                    <span className="rounded-full border border-rule bg-surface px-2.5 py-1">
                      Testo via OCR
                    </span>
                  ) : null}
                </div>
                <div className="overflow-x-auto pb-1">
                  <CvSheet key={selected.id} cv={selected} />
                </div>
              </div>
            </div>
          </div>
        ) : null}
      </div>
    </>
  );
}
