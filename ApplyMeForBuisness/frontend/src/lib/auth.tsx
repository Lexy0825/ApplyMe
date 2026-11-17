import { createContext, useCallback, useContext, useSyncExternalStore, type ReactNode } from "react";
import type { AuthSession } from "../types";
import { clearSession, login as loginRequest, readSession, SESSION_EVENT, saveSession } from "./api";

interface AuthValue {
  session: AuthSession | null;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => void;
  acceptSession: (session: AuthSession) => void;
}

const AuthContext = createContext<AuthValue | null>(null);

const listeners = new Set<() => void>();
let snapshot = readSession();

function emit(): void {
  snapshot = readSession();
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  const handler = () => emit();
  window.addEventListener(SESSION_EVENT, handler);
  window.addEventListener("storage", handler);
  return () => {
    listeners.delete(listener);
    window.removeEventListener(SESSION_EVENT, handler);
    window.removeEventListener("storage", handler);
  };
}

function getSnapshot(): AuthSession | null {
  return snapshot;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const session = useSyncExternalStore(subscribe, getSnapshot, () => null);

  const signIn = useCallback(async (email: string, password: string) => {
    const next = await loginRequest(email, password);
    saveSession(next);
    emit();
  }, []);

  const signOut = useCallback(() => {
    clearSession();
    emit();
  }, []);

  const acceptSession = useCallback((next: AuthSession) => {
    saveSession(next);
    emit();
  }, []);

  return (
    <AuthContext.Provider value={{ session, signIn, signOut, acceptSession }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
