import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import {
  loginRequest,
  signupRequest,
  type AuthSession,
  type SignupPending,
} from "./authClient";
import {
  AUTH_CHANGE_EVENT,
  clearSession,
  readSession,
  saveSession,
} from "./session";

interface AuthValue {
  session: AuthSession | null;
  user: AuthSession["user"] | null;
  signIn: (email: string, password: string) => Promise<AuthSession>;
  signUp: (payload: {
    email: string;
    password: string;
    fullName: string;
    marketingConsent: boolean;
    cookieConsent: boolean;
    captchaToken: string;
    captchaAnswer: string;
  }) => Promise<SignupPending>;
  signOut: () => void;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<AuthSession | null>(() => readSession());

  useEffect(() => {
    const sync = () => setSession(readSession());
    window.addEventListener(AUTH_CHANGE_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(AUTH_CHANGE_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    const next = await loginRequest(email, password);
    saveSession(next);
    setSession(next);
    return next;
  }, []);

  const signUp = useCallback(
    async (payload: Parameters<typeof signupRequest>[0]) => {
      // Sign-up deliberately does not create a session: the account exists but
      // stays unusable until the email confirmation link has been consumed.
      return signupRequest(payload);
    },
    [],
  );

  const signOut = useCallback(() => {
    clearSession();
    setSession(null);
  }, []);

  const value = useMemo(
    () => ({ session, user: session?.user ?? null, signIn, signUp, signOut }),
    [session, signIn, signUp, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth deve essere usato dentro AuthProvider");
  return value;
}
