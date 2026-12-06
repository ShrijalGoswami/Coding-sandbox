import type {
  EvaluatorSubmission, ReadyStatus, RunMode, RunResult, SessionInfo, SubmissionResult, TaskDetail, TaskSummary,
  WorkspaceData,
} from "./types";
import { encodeBase64Utf8 } from "./encoding";
import { getSessionId } from "./session";

export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: Record<string, unknown>,
  ) {
    super(message);
  }
}

interface RequestOptions {
  method?: string;
  body?: unknown;
  timeoutMs?: number;
  auth?: boolean;
  headers?: Record<string, string>;
}

async function request<T>(path: string, { method = "GET", body, timeoutMs = 30_000, auth = true, headers: extra }: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { ...extra };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth) {
    const sid = getSessionId();
    if (sid) headers["X-Session-Id"] = sid;
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
  } catch (err) {
    const aborted = err instanceof DOMException && err.name === "AbortError";
    throw new ApiError(0, aborted ? "timeout" : "network_error",
      aborted ? "The server took too long to respond." : "Cannot reach the server. Check your connection.");
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) {
    let code = "http_error";
    let message = `Request failed (${res.status})`;
    let details: Record<string, unknown> | undefined;
    try {
      const data = await res.json();
      code = data?.error?.code ?? code;
      message = data?.error?.message ?? message;
      details = data?.error?.details;
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, code, message, details);
  }
  return (await res.json()) as T;
}

// Free-tier hosts can take ~1 minute to wake up, so execution calls get generous timeouts.
const EXEC_TIMEOUT = 180_000;

export const api = {
  ready: () => request<ReadyStatus>("/ready", { auth: false, timeoutMs: 90_000 }),
  createSession: (displayName: string | null) =>
    request<SessionInfo>("/api/v1/sessions", { method: "POST", body: { display_name: displayName }, auth: false, timeoutMs: 90_000 }),
  me: () => request<SessionInfo>("/api/v1/sessions/me"),
  listTasks: () => request<{ items: TaskSummary[] }>("/api/v1/tasks", { timeoutMs: 90_000 }),
  getTask: (taskId: string) => request<TaskDetail>(`/api/v1/tasks/${encodeURIComponent(taskId)}`, { timeoutMs: 90_000 }),
  getWorkspace: (taskId: string) => request<WorkspaceData>(`/api/v1/tasks/${encodeURIComponent(taskId)}/workspace`, { timeoutMs: 90_000 }),
  saveWorkspace: (taskId: string, expectedRevision: number, files: Record<string, string>, folders: string[]) =>
    request<{ revision: number; saved_at: string }>(`/api/v1/tasks/${encodeURIComponent(taskId)}/workspace`, {
      method: "PUT",
      body: {
        expected_revision: expectedRevision,
        // Base64 so the hosting edge firewall never sees raw source code (ADR-012).
        files: Object.entries(files).map(([path, content]) => ({ path, content_b64: encodeBase64Utf8(content) })),
        folders,
      },
    }),
  resetWorkspace: (taskId: string) =>
    request<WorkspaceData>(`/api/v1/tasks/${encodeURIComponent(taskId)}/workspace/reset`, { method: "POST" }),
  createRun: (taskId: string, mode: RunMode, workspaceRevision: number, target: string | null = null) =>
    request<RunResult>("/api/v1/runs", {
      method: "POST",
      body: { task_id: taskId, mode, target, workspace_revision: workspaceRevision },
      timeoutMs: EXEC_TIMEOUT,
    }),
  submit: (taskId: string, workspaceRevision: number) =>
    request<SubmissionResult>("/api/v1/submissions", {
      method: "POST",
      body: { task_id: taskId, workspace_revision: workspaceRevision },
      timeoutMs: EXEC_TIMEOUT,
    }),
  listRuns: (taskId: string, limit = 10) =>
    request<{ items: RunResult[] }>(`/api/v1/tasks/${encodeURIComponent(taskId)}/runs?limit=${limit}`),
  listSubmissions: (taskId: string) =>
    request<{ items: SubmissionResult[] }>(`/api/v1/tasks/${encodeURIComponent(taskId)}/submissions`),
};

// Evaluator endpoints. The token travels only in this header: never in the URL, never with a session ID.
export const adminApi = {
  listSubmissions: (token: string, limit = 200) =>
    request<EvaluatorSubmission[]>(`/api/v1/admin/submissions?limit=${limit}`, {
      auth: false,
      headers: { "X-Admin-Token": token },
      timeoutMs: 90_000,
    }),
};
