import { useEffect, useState } from "react";

interface AsyncState<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
}

/**
 * Carica un dato in modo dichiarativo. `key` identifica la richiesta: quando
 * cambia, la richiesta viene rifatta. Le richieste vecchie vengono ignorate.
 */
export default function useAsync<T>(key: string, task: () => Promise<T>): AsyncState<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    task()
      .then((result) => {
        if (!active) return;
        setData(result);
        setLoading(false);
      })
      .catch((cause: unknown) => {
        if (!active) return;
        setError(cause instanceof Error ? cause.message : "Errore imprevisto. Riprova.");
        setLoading(false);
      });

    return () => {
      active = false;
    };
    // `task` è ricreato a ogni render: la chiave esplicita controlla il reload.
  }, [key]);

  return { data, loading, error };
}
