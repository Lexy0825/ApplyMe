const LABELS: Record<string, string> = {
  pending: "In verifica",
  verified: "Verificata",
  rejected: "Rifiutata",
  suspended: "Sospesa",
  draft: "Bozza",
  analyzed: "Analizzata",
  matching: "Matching",
  matched: "Completata",
  archived: "Archiviata",
  queued: "In coda",
  running: "In corso",
  completed: "Completato",
  failed: "Non riuscito",
};

export default function StatusBadge({ status }: { status: string }) {
  return <span className={`status status-${status}`}>{LABELS[status] ?? status}</span>;
}
