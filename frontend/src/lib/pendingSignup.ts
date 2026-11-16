export interface PendingSignup {
  email: string;
  pendingToken: string;
  emailSent?: boolean;
  createdAt: number;
}

const STORAGE_KEY = "applyme.auth.pending-signup";

export function savePendingSignup(pending: PendingSignup): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(pending));
}

export function readPendingSignup(): PendingSignup | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const value = JSON.parse(raw) as Partial<PendingSignup>;
    if (
      typeof value.email !== "string" ||
      typeof value.pendingToken !== "string" ||
      typeof value.createdAt !== "number"
    ) {
      return null;
    }
    return {
      email: value.email,
      pendingToken: value.pendingToken,
      emailSent: value.emailSent,
      createdAt: value.createdAt,
    };
  } catch {
    return null;
  }
}

export function clearPendingSignup(): void {
  localStorage.removeItem(STORAGE_KEY);
}
