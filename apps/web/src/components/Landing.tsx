"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ArrowRight, Bug, Clock, CodeXml, LoaderCircle, Server, Wrench } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { clearSession, storeSession, useStoredSession } from "@/lib/session";
import type { TaskSummary } from "@/lib/types";
import { StatusPill } from "./ui/StatusPill";

type Backend = "checking" | "waking" | "ready" | "down";

const TYPE_ICON: Record<string, React.ReactNode> = {
  debugging: <Bug size={15} />,
  feature: <Wrench size={15} />,
  api: <Server size={15} />,
};

export function Landing() {
  const router = useRouter();
  const session = useStoredSession();
  const [tasks, setTasks] = useState<TaskSummary[] | null>(null);
  const [name, setName] = useState("");
  const [backend, setBackend] = useState<Backend>("checking");
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadTasks = useCallback(async () => {
    try {
      const { items } = await api.listTasks();
      setTasks(items);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) clearSession();
      setError(err instanceof ApiError ? err.message : "Could not load tasks.");
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    api
      .listTasks()
      .then(({ items }) => {
        if (!cancelled) setTasks(items);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 401) clearSession();
        setError(err instanceof ApiError ? err.message : "Could not load tasks.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Free-tier servers sleep when idle: poll readiness so the candidate sees what's happening.
  useEffect(() => {
    let cancelled = false;
    let attempts = 0;
    const check = async () => {
      attempts += 1;
      try {
        const r = await api.ready();
        if (cancelled) return;
        if (r.database && r.runner) {
          setBackend("ready");
          return;
        }
        setBackend("waking");
      } catch {
        if (cancelled) return;
        setBackend(attempts > 30 ? "down" : "waking");
      }
      if (!cancelled && attempts <= 40) setTimeout(check, 3000);
    };
    void check();
    return () => {
      cancelled = true;
    };
  }, []);

  const start = async (taskId?: string) => {
    setStarting(true);
    setError(null);
    try {
      let current = session;
      if (!current) {
        const created = await api.createSession(name.trim() || null);
        current = { sessionId: created.session_id, displayName: created.display_name };
        storeSession(current);
      }
      router.push(`/workspace/${taskId ?? tasks?.[0]?.id ?? "debugging-basics"}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start the assessment.");
      setStarting(false);
    }
  };

  return (
    <main className="min-h-full bg-ide-base">
      <div className="mx-auto flex min-h-full max-w-4xl flex-col px-6 py-14 sm:py-20">
        <header className="flex items-center gap-2.5 text-ide-muted">
          <CodeXml size={18} className="text-ide-accent" />
          <span className="text-[13px] font-medium tracking-wide">SDE Sandbox</span>
          <BackendBadge state={backend} />
        </header>

        <section className="mt-12 max-w-2xl">
          <h1 className="text-[28px] font-semibold leading-tight tracking-tight text-[#eef0f4] sm:text-[32px]">
            Coding assessment workspace
          </h1>
          <p className="mt-3 text-[14px] leading-relaxed text-ide-muted">
            Three practical tasks in a real editor: debug existing code, implement a feature, and build API endpoints.
            Run your code and the test suite in an isolated sandbox, then submit when you are happy with it. Your work
            is saved automatically.
          </p>
        </section>

        <section className="mt-9 rounded-lg border border-ide-line bg-ide-side p-4 sm:p-5">
          {session ? (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-[13px] text-ide-muted">
                Continuing as <span className="font-medium text-ide-text">{session.displayName ?? "candidate"}</span>.
                Your progress is restored on this browser.
              </p>
              <button
                type="button"
                onClick={() => {
                  clearSession();
                  void loadTasks();
                }}
                className="text-[12px] text-ide-dim underline-offset-2 hover:text-ide-muted hover:underline"
              >
                Start a new attempt
              </button>
            </div>
          ) : (
            <form
              className="flex flex-col gap-3 sm:flex-row sm:items-end"
              onSubmit={(e) => {
                e.preventDefault();
                void start();
              }}
            >
              <label className="flex flex-1 flex-col gap-1.5">
                <span className="text-[12px] text-ide-muted">Your name (shown to reviewers)</span>
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  maxLength={80}
                  placeholder="e.g. Ada Lovelace"
                  className="h-9 rounded border border-ide-line bg-ide-base px-3 text-[13px] outline-none placeholder:text-ide-dim focus:border-ide-accent"
                />
              </label>
              <button
                type="submit"
                disabled={starting}
                className="inline-flex h-9 items-center justify-center gap-2 rounded bg-ide-accent px-4 text-[13px] font-medium text-white transition-colors hover:bg-[#5d99ff] disabled:opacity-60"
              >
                {starting ? <LoaderCircle size={14} className="animate-spin" /> : null}
                Start assessment
                <ArrowRight size={14} />
              </button>
            </form>
          )}
          {error && <p className="mt-3 text-[12px] text-ide-bad">{error}</p>}
        </section>

        <section className="mt-6 grid gap-3 sm:grid-cols-3" aria-label="Tasks">
          {(tasks ?? [null, null, null]).map((task, i) =>
            task ? (
              <TaskCard key={task.id} task={task} index={i} disabled={starting} onOpen={() => void start(task.id)} />
            ) : (
              <div key={i} className="h-44 animate-pulse rounded-lg border border-ide-line bg-ide-side/60" />
            ),
          )}
        </section>

        <footer className="mt-auto pt-14 text-[12px] leading-relaxed text-ide-dim">
          Code runs in a separate sandbox service with no network access, strict time and memory limits, and a fresh
          workspace for every run. Shortcuts: <Kbd>Ctrl S</Kbd> save · <Kbd>Ctrl Enter</Kbd> run ·{" "}
          <Kbd>Ctrl Shift Enter</Kbd> test · <Kbd>Ctrl P</Kbd> open file.
          <span className="mt-2 block">
            Reviewer?{" "}
            <Link href="/admin" className="text-ide-muted underline-offset-2 hover:text-ide-text hover:underline">
              Open the evaluator dashboard
            </Link>
          </span>
        </footer>
      </div>
    </main>
  );
}

function TaskCard({ task, index, disabled, onOpen }: { task: TaskSummary; index: number; disabled: boolean; onOpen: () => void }) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onOpen}
      className="group flex h-full flex-col rounded-lg border border-ide-line bg-ide-side p-4 text-left transition-colors hover:border-[#343a46] hover:bg-ide-raised disabled:opacity-70"
    >
      <div className="flex items-center justify-between text-ide-muted">
        <span className="inline-flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wider">
          {TYPE_ICON[task.type] ?? <CodeXml size={15} />}
          Task {index + 1}
        </span>
        {task.progress && <StatusPill status={task.progress.status} />}
      </div>
      <h2 className="mt-3 text-[14px] font-semibold leading-snug text-[#eef0f4]">{task.title}</h2>
      <p className="mt-1.5 flex-1 text-[12.5px] leading-relaxed text-ide-muted">{task.summary}</p>
      <div className="mt-4 flex items-center justify-between text-[11.5px] text-ide-dim">
        <span className="inline-flex items-center gap-1.5">
          <Clock size={12} /> ~{task.estimated_minutes} min · {task.language} · {task.difficulty}
        </span>
        <ArrowRight size={14} className="text-ide-dim transition-transform group-hover:translate-x-0.5 group-hover:text-ide-accent" />
      </div>
    </button>
  );
}

function BackendBadge({ state }: { state: Backend }) {
  const map: Record<Backend, { text: string; cls: string }> = {
    checking: { text: "Connecting…", cls: "text-ide-dim" },
    waking: { text: "Waking up sandbox servers (free tier, up to a minute)…", cls: "text-ide-warn" },
    ready: { text: "Sandbox ready", cls: "text-ide-ok" },
    down: { text: "Sandbox unreachable. Try again shortly.", cls: "text-ide-bad" },
  };
  const { text, cls } = map[state];
  return (
    <span className={`ml-auto inline-flex items-center gap-1.5 text-[12px] ${cls}`} role="status">
      {state === "checking" || state === "waking" ? <LoaderCircle size={12} className="animate-spin" /> : <span className="size-1.5 rounded-full bg-current" />}
      {text}
    </span>
  );
}

function Kbd({ children }: { children: React.ReactNode }) {
  return <kbd className="rounded border border-ide-line bg-ide-side px-1 py-px font-mono text-[11px] text-ide-muted">{children}</kbd>;
}
