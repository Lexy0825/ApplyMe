import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { api } from "./api";
import { useAuth } from "./auth";

interface AppStateValue {
  savedJobIds: string[];
  toggleSaved: (jobId: string) => void;
  /** Ultimo annuncio per cui l'utente ha approvato il CV adattato. */
  approvedCvJobId: string | null;
  approveCv: (jobId: string) => void;
}

const AppStateContext = createContext<AppStateValue | null>(null);

export function AppStateProvider({ children }: { children: ReactNode }) {
  const { session } = useAuth();
  const [savedJobIds, setSavedJobIds] = useState<string[]>([]);
  const [approvedCvJobId, setApprovedCvJobId] = useState<string | null>(null);

  // L'approvazione è persistita nel backend: ricostruirla al reload evita che
  // la lettera sembri bloccata dopo un refresh. Senza sessione non chiamiamo
  // endpoint protetti dalla pagina pubblica.
  useEffect(() => {
    if (!session) {
      setApprovedCvJobId(null);
      return;
    }
    let active = true;
    api
      .listCvVersions()
      .then((result) => {
        const approved = result.data.find(
          (version) => version.status === "approved" && version.jobId,
        );
        if (active && approved?.jobId) setApprovedCvJobId(approved.jobId);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [session]);

  const toggleSaved = useCallback((jobId: string) => {
    setSavedJobIds((current) =>
      current.includes(jobId) ? current.filter((id) => id !== jobId) : [...current, jobId],
    );
  }, []);

  const approveCv = useCallback((jobId: string) => {
    setApprovedCvJobId(jobId);
  }, []);

  const value = useMemo(
    () => ({ savedJobIds, toggleSaved, approvedCvJobId, approveCv }),
    [savedJobIds, toggleSaved, approvedCvJobId, approveCv],
  );

  return <AppStateContext.Provider value={value}>{children}</AppStateContext.Provider>;
}

export function useAppState(): AppStateValue {
  const value = useContext(AppStateContext);
  if (!value) throw new Error("useAppState deve essere usato dentro AppStateProvider");
  return value;
}
