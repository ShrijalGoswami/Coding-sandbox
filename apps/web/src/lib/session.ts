import { useMemo, useSyncExternalStore } from "react";

const KEY = "sde-sandbox:session";
const CHANGE_EVENT = "sde-sandbox:session-change";

export interface StoredSession {
  sessionId: string;
  displayName: string | null;
}

export function getStoredSession(): StoredSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as StoredSession) : null;
  } catch {
    return null;
  }
}

export function getSessionId(): string | null {
  return getStoredSession()?.sessionId ?? null;
}

export function storeSession(session: StoredSession): void {
  window.localStorage.setItem(KEY, JSON.stringify(session));
  window.dispatchEvent(new Event(CHANGE_EVENT));
}

export function clearSession(): void {
  window.localStorage.removeItem(KEY);
  window.dispatchEvent(new Event(CHANGE_EVENT));
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener("storage", onChange);
  window.addEventListener(CHANGE_EVENT, onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(CHANGE_EVENT, onChange);
  };
}

/** Reactive view of the stored session (null during server render). */
export function useStoredSession(): StoredSession | null {
  const raw = useSyncExternalStore(subscribe, () => window.localStorage.getItem(KEY), () => null);
  return useMemo(() => {
    try {
      return raw ? (JSON.parse(raw) as StoredSession) : null;
    } catch {
      return null;
    }
  }, [raw]);
}

// ----- local draft backup (protects unsaved edits across refreshes and outages)
export interface Draft {
  baseRevision: number;
  files: Record<string, string>;
  folders: string[];
  at: number;
}

const draftKey = (sessionId: string, taskId: string) => `sde-sandbox:draft:${sessionId}:${taskId}`;

export function loadDraft(sessionId: string, taskId: string): Draft | null {
  try {
    const raw = window.localStorage.getItem(draftKey(sessionId, taskId));
    return raw ? (JSON.parse(raw) as Draft) : null;
  } catch {
    return null;
  }
}

export function saveDraft(sessionId: string, taskId: string, draft: Draft): void {
  try {
    window.localStorage.setItem(draftKey(sessionId, taskId), JSON.stringify(draft));
  } catch {
    /* storage full or disabled: server autosave still protects the work */
  }
}

export function clearDraft(sessionId: string, taskId: string): void {
  window.localStorage.removeItem(draftKey(sessionId, taskId));
}
