import { useSyncExternalStore } from "react";
import type { EvaluatorSubmission, TestCounts } from "./types";

// ----- evaluator token: sessionStorage only, so it is gone when the tab closes

const TOKEN_KEY = "sde-sandbox:admin-token";
const TOKEN_EVENT = "sde-sandbox:admin-token-change";

function readToken(): string | null {
  try {
    return window.sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function storeAdminToken(token: string): void {
  try {
    window.sessionStorage.setItem(TOKEN_KEY, token);
  } catch {
    /* storage disabled: the dashboard still works until the page is reloaded */
  }
  window.dispatchEvent(new Event(TOKEN_EVENT));
}

export function clearAdminToken(): void {
  try {
    window.sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    /* nothing stored */
  }
  window.dispatchEvent(new Event(TOKEN_EVENT));
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener(TOKEN_EVENT, onChange);
  return () => window.removeEventListener(TOKEN_EVENT, onChange);
}

/** The evaluator token for this tab (null during server render). */
export function useAdminToken(): string | null {
  return useSyncExternalStore(subscribe, readToken, () => null);
}

// ----- pure helpers (unit-tested)

export type Outcome = "passing" | "failing" | "error" | "pending";

export interface Score {
  passed: number;
  total: number;
}

export function scoreOf(counts: TestCounts | null | undefined): Score | null {
  return counts ? { passed: counts.passed, total: counts.total } : null;
}

export function scoreText(score: Score | null): string {
  return score ? `${score.passed}/${score.total}` : "–";
}

export function publicScore(sub: EvaluatorSubmission): Score | null {
  return scoreOf(sub.public_test_cases ?? sub.public_tests);
}

export function hiddenScore(sub: EvaluatorSubmission): Score | null {
  return scoreOf(sub.hidden_tests);
}

/** Public + hidden, the number a reviewer compares candidates by. */
export function overallScore(sub: EvaluatorSubmission): Score | null {
  const parts = [publicScore(sub), hiddenScore(sub)].filter((s): s is Score => s !== null);
  if (parts.length === 0) return null;
  return parts.reduce((a, b) => ({ passed: a.passed + b.passed, total: a.total + b.total }));
}

export function outcomeOf(sub: EvaluatorSubmission): Outcome {
  if (sub.grading_status === "error") return "error";
  if (sub.grading_status !== "graded") return "pending";
  const pub = publicScore(sub);
  const hidden = hiddenScore(sub);
  const publicOk = pub !== null && pub.total > 0 && pub.passed === pub.total;
  const hiddenOk = hidden === null || hidden.passed === hidden.total;
  return publicOk && hiddenOk ? "passing" : "failing";
}

export function candidateName(sub: EvaluatorSubmission): string {
  return sub.display_name?.trim() || "Anonymous candidate";
}

const byNewest = (a: EvaluatorSubmission, b: EvaluatorSubmission) =>
  Date.parse(b.submitted_at) - Date.parse(a.submitted_at);

/** The latest submission per candidate and task (the one that counts), newest first. */
export function latestPerCandidate(items: EvaluatorSubmission[]): EvaluatorSubmission[] {
  const seen = new Set<string>();
  const out: EvaluatorSubmission[] = [];
  for (const sub of [...items].sort(byNewest)) {
    const key = `${sub.session_id}:${sub.task_id}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(sub);
  }
  return out;
}

/** Every submission by the same candidate for the same task, oldest first (attempt 1, 2, …). */
export function attemptsOf(items: EvaluatorSubmission[], sub: EvaluatorSubmission): EvaluatorSubmission[] {
  return items
    .filter((s) => s.session_id === sub.session_id && s.task_id === sub.task_id)
    .sort((a, b) => -byNewest(a, b));
}

export interface SubmissionFilter {
  taskId: string; // "all" or a task id
  query: string; // matches the candidate name or the start of the session id
  latestOnly: boolean;
}

export function filterSubmissions(items: EvaluatorSubmission[], filter: SubmissionFilter): EvaluatorSubmission[] {
  const q = filter.query.trim().toLowerCase();
  const pool = filter.latestOnly ? latestPerCandidate(items) : [...items].sort(byNewest);
  return pool.filter(
    (s) =>
      (filter.taskId === "all" || s.task_id === filter.taskId) &&
      (!q || candidateName(s).toLowerCase().includes(q) || s.session_id.toLowerCase().startsWith(q)),
  );
}

export interface DashboardStats {
  candidates: number;
  submissions: number;
  passing: number; // latest submissions that pass every public and hidden test
}

export function statsOf(items: EvaluatorSubmission[]): DashboardStats {
  return {
    candidates: new Set(items.map((s) => s.session_id)).size,
    submissions: items.length,
    passing: latestPerCandidate(items).filter((s) => outcomeOf(s) === "passing").length,
  };
}
