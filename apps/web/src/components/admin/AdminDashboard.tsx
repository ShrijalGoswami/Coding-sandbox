"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { CodeXml, KeyRound, LoaderCircle, LogOut, RefreshCw, Search } from "lucide-react";
import { adminApi, api, ApiError } from "@/lib/api";
import {
  attemptsOf, candidateName, clearAdminToken, filterSubmissions, hiddenScore, outcomeOf, publicScore, scoreText,
  statsOf, storeAdminToken, useAdminToken,
} from "@/lib/admin";
import type { EvaluatorSubmission } from "@/lib/types";
import { OutcomeBadge } from "./OutcomeBadge";
import { formatWhen, SubmissionDetail } from "./SubmissionDetail";

const isAuthError = (err: unknown) => err instanceof ApiError && (err.status === 401 || err.status === 403);

function describe(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 401 || err.status === 403) return "That evaluator token is not valid.";
    if (err.status === 404) return "Evaluator endpoints are disabled on this server (ADMIN_TOKEN is not set).";
    if (err.status === 0) return `${err.message} The API may still be waking up (free tier, up to a minute).`;
    return err.message;
  }
  return "Could not load submissions.";
}

export function AdminDashboard() {
  const token = useAdminToken();
  const [items, setItems] = useState<EvaluatorSubmission[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [taskTitles, setTaskTitles] = useState<Record<string, string>>({});

  // A token kept in this tab loads the list once (after a refresh of the page).
  useEffect(() => {
    if (!token || items !== null || error !== null || busy) return;
    let cancelled = false;
    adminApi
      .listSubmissions(token)
      .then((list) => {
        if (!cancelled) setItems(list);
      })
      .catch((err) => {
        if (cancelled) return;
        if (isAuthError(err)) clearAdminToken();
        setError(describe(err));
      });
    return () => {
      cancelled = true;
    };
  }, [token, items, error, busy]);

  // Task titles for labels and the filter (public data, no token needed).
  useEffect(() => {
    let cancelled = false;
    api
      .listTasks()
      .then(({ items: tasks }) => {
        if (!cancelled) setTaskTitles(Object.fromEntries(tasks.map((t) => [t.id, t.title])));
      })
      .catch(() => {
        /* labels fall back to task ids */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const open = async (candidate: string) => {
    const t = candidate.trim();
    if (!t) return;
    setBusy(true);
    setError(null);
    try {
      const list = await adminApi.listSubmissions(t);
      setItems(list);
      storeAdminToken(t);
    } catch (err) {
      if (isAuthError(err)) {
        clearAdminToken();
        setItems(null); // back to the token form
      }
      setError(describe(err));
    } finally {
      setBusy(false);
    }
  };

  const signOut = () => {
    clearAdminToken();
    setItems(null);
    setError(null);
  };

  if (items === null) {
    const restoring = token !== null && error === null;
    return (
      <TokenGate
        restoring={restoring}
        busy={busy}
        error={error}
        canRetry={token !== null && error !== null}
        onSubmit={(t) => void open(t)}
        onRetry={() => token && void open(token)}
      />
    );
  }

  return (
    <Dashboard
      items={items}
      taskTitles={taskTitles}
      busy={busy}
      error={error}
      onRefresh={() => token && void open(token)}
      onSignOut={signOut}
    />
  );
}

function TokenGate({ restoring, busy, error, canRetry, onSubmit, onRetry }: {
  restoring: boolean;
  busy: boolean;
  error: string | null;
  canRetry: boolean;
  onSubmit: (token: string) => void;
  onRetry: () => void;
}) {
  const [value, setValue] = useState("");
  return (
    <main className="flex min-h-full items-center justify-center bg-ide-base px-6 py-16">
      <div className="w-full max-w-md rounded-lg border border-ide-line bg-ide-side p-6">
        <div className="flex items-center gap-2 text-ide-muted">
          <CodeXml size={16} className="text-ide-accent" />
          <span className="text-[12.5px] font-medium tracking-wide">SDE Sandbox</span>
        </div>
        <h1 className="mt-4 text-[20px] font-semibold text-[#eef0f4]">Evaluator dashboard</h1>
        <p className="mt-1.5 text-[12.5px] leading-relaxed text-ide-muted">
          Review every submission: the candidate&apos;s files, public and hidden test results, and the grading output.
        </p>

        {restoring ? (
          <p className="mt-6 inline-flex items-center gap-2 text-[12.5px] text-ide-muted" role="status">
            <LoaderCircle size={14} className="animate-spin" /> Loading submissions… (the API can take up to a minute to wake up)
          </p>
        ) : (
          <form
            className="mt-6 flex flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              onSubmit(value);
            }}
          >
            <label className="flex flex-col gap-1.5">
              <span className="text-[12px] text-ide-muted">Evaluator token</span>
              <input
                type="password"
                value={value}
                onChange={(e) => setValue(e.target.value)}
                autoComplete="off"
                spellCheck={false}
                autoFocus
                placeholder="ADMIN_TOKEN from the API service"
                className="h-9 rounded border border-ide-line bg-ide-base px-3 font-mono text-[13px] outline-none placeholder:font-sans placeholder:text-ide-dim focus:border-ide-accent"
              />
            </label>
            <button
              type="submit"
              disabled={busy || !value.trim()}
              className="inline-flex h-9 items-center justify-center gap-2 rounded bg-ide-accent px-4 text-[13px] font-medium text-white transition-colors hover:bg-[#5d99ff] disabled:opacity-60"
            >
              {busy ? <LoaderCircle size={14} className="animate-spin" /> : <KeyRound size={14} />}
              Open dashboard
            </button>
          </form>
        )}

        {error && (
          <div className="mt-3 flex flex-wrap items-center gap-2 text-[12px] text-ide-bad" role="alert">
            <span>{error}</span>
            {canRetry && (
              <button type="button" onClick={onRetry} disabled={busy} className="text-ide-muted underline-offset-2 hover:text-ide-text hover:underline">
                Try again
              </button>
            )}
          </div>
        )}

        <p className="mt-6 text-[11.5px] leading-relaxed text-ide-dim">
          The token stays in this browser tab only and is sent only to the API, in a request header.
        </p>
        <Link href="/" className="mt-3 inline-block text-[12px] text-ide-muted underline-offset-2 hover:text-ide-text hover:underline">
          Back to the assessment
        </Link>
      </div>
    </main>
  );
}

function Dashboard({ items, taskTitles, busy, error, onRefresh, onSignOut }: {
  items: EvaluatorSubmission[];
  taskTitles: Record<string, string>;
  busy: boolean;
  error: string | null;
  onRefresh: () => void;
  onSignOut: () => void;
}) {
  const [taskId, setTaskId] = useState("all");
  const [query, setQuery] = useState("");
  const [latestOnly, setLatestOnly] = useState(true);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const visible = useMemo(() => filterSubmissions(items, { taskId, query, latestOnly }), [items, taskId, query, latestOnly]);
  const stats = useMemo(() => statsOf(items), [items]);
  const taskIds = useMemo(
    () => [...new Set([...Object.keys(taskTitles), ...items.map((s) => s.task_id)])].sort(),
    [items, taskTitles],
  );
  const title = (id: string) => taskTitles[id] ?? id;
  const selected = items.find((s) => s.submission_id === selectedId) ?? visible[0] ?? null;

  return (
    <main className="flex h-dvh flex-col bg-ide-base">
      <header className="flex h-12 shrink-0 items-center gap-3 border-b border-ide-line px-4">
        <Link href="/" className="inline-flex items-center gap-2 text-ide-muted hover:text-ide-text">
          <CodeXml size={16} className="text-ide-accent" />
          <span className="text-[12.5px] font-medium tracking-wide">SDE Sandbox</span>
        </Link>
        <span className="text-ide-dim">/</span>
        <h1 className="text-[13px] font-medium text-ide-text">Evaluator dashboard</h1>
        {error && <span className="ml-3 truncate text-[12px] text-ide-bad" role="alert">{error}</span>}
        <div className="ml-auto flex items-center gap-1">
          <button type="button" onClick={onRefresh} disabled={busy}
            className="inline-flex items-center gap-1.5 rounded px-2 py-1 text-[12px] text-ide-muted hover:bg-ide-raised hover:text-ide-text disabled:opacity-60">
            <RefreshCw size={13} className={busy ? "animate-spin" : ""} /> Refresh
          </button>
          <button type="button" onClick={onSignOut}
            className="inline-flex items-center gap-1.5 rounded px-2 py-1 text-[12px] text-ide-muted hover:bg-ide-raised hover:text-ide-text">
            <LogOut size={13} /> Sign out
          </button>
        </div>
      </header>

      <div className="flex min-h-0 flex-1 flex-col md:flex-row">
        <aside className="flex max-h-[45vh] shrink-0 flex-col border-b border-ide-line bg-ide-side md:max-h-none md:w-[360px] md:border-b-0 md:border-r">
          <div className="grid grid-cols-3 gap-2 border-b border-ide-line p-3 text-center">
            <Stat label="Candidates" value={stats.candidates} />
            <Stat label="Submissions" value={stats.submissions} />
            <Stat label="All tests pass" value={stats.passing} />
          </div>

          <div className="flex flex-col gap-2 border-b border-ide-line p-3">
            <div className="relative">
              <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-ide-dim" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search name or session id"
                aria-label="Search submissions"
                className="h-8 w-full rounded border border-ide-line bg-ide-base pl-8 pr-2 text-[12.5px] outline-none placeholder:text-ide-dim focus:border-ide-accent"
              />
            </div>
            <div className="flex items-center gap-2">
              <select
                value={taskId}
                onChange={(e) => setTaskId(e.target.value)}
                aria-label="Filter by task"
                className="h-8 min-w-0 flex-1 rounded border border-ide-line bg-ide-base px-2 text-[12.5px] outline-none focus:border-ide-accent"
              >
                <option value="all">All tasks</option>
                {taskIds.map((id) => (
                  <option key={id} value={id}>{title(id)}</option>
                ))}
              </select>
              <label className="flex shrink-0 items-center gap-1.5 text-[12px] text-ide-muted" title="Only the latest submission per candidate and task counts">
                <input type="checkbox" checked={latestOnly} onChange={(e) => setLatestOnly(e.target.checked)} className="accent-ide-accent" />
                Latest only
              </label>
            </div>
          </div>

          <ul className="min-h-0 flex-1 overflow-auto" aria-label="Submissions">
            {visible.length === 0 && (
              <li className="px-4 py-6 text-center text-[12.5px] text-ide-dim">
                {items.length === 0 ? "No submissions yet." : "No submissions match these filters."}
              </li>
            )}
            {visible.map((s) => {
              // With "latest only", an earlier attempt still highlights its candidate's row.
              const isSelected =
                selected !== null &&
                (selected.submission_id === s.submission_id ||
                  (latestOnly && selected.session_id === s.session_id && selected.task_id === s.task_id));
              return (
                <li key={s.submission_id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(s.submission_id)}
                    aria-current={isSelected ? "true" : undefined}
                    className={`flex w-full flex-col gap-1 border-b border-ide-line/70 px-4 py-2.5 text-left ${isSelected ? "bg-ide-active" : "hover:bg-ide-raised"}`}
                  >
                    <span className="flex items-center gap-2">
                      <span className="min-w-0 flex-1 truncate text-[13px] font-medium text-ide-text">{candidateName(s)}</span>
                      <OutcomeBadge outcome={outcomeOf(s)} />
                    </span>
                    <span className="truncate text-[12px] text-ide-muted">{title(s.task_id)}</span>
                    <span className="flex items-center gap-3 text-[11.5px] text-ide-dim">
                      <span>Public {scoreText(publicScore(s))}</span>
                      <span>Hidden {scoreText(hiddenScore(s))}</span>
                      <span className="ml-auto">{formatWhen(s.submitted_at)}</span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </aside>

        <section className="min-h-0 min-w-0 flex-1 overflow-auto bg-ide-editor" aria-label="Submission detail">
          {selected ? (
            <SubmissionDetail
              key={selected.submission_id}
              sub={selected}
              attempts={attemptsOf(items, selected)}
              taskTitle={title(selected.task_id)}
              onSelect={setSelectedId}
            />
          ) : (
            <p className="p-6 text-[12.5px] text-ide-dim">Select a submission to review it.</p>
          )}
        </section>
      </div>
    </main>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <div className="text-[18px] font-semibold text-[#eef0f4]">{value}</div>
      <div className="text-[11px] text-ide-dim">{label}</div>
    </div>
  );
}
