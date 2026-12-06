import type { RunResult } from "./types";

export type TerminalEvent =
  | { type: "exec-start"; label: string }
  | { type: "exec-result"; label: string; run: RunResult }
  | { type: "exec-error"; label: string; message: string }
  | { type: "info"; message: string };

type Listener = (event: TerminalEvent) => void;
const listeners = new Set<Listener>();

export const terminalBus = {
  emit(event: TerminalEvent) {
    listeners.forEach((l) => l(event));
  },
  subscribe(listener: Listener): () => void {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
};
