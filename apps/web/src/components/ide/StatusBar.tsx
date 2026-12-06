"use client";

import { CircleCheck, CircleX, LoaderCircle, ShieldCheck } from "lucide-react";
import { languageFor, languageLabel } from "@/lib/paths";
import { useWorkspace } from "@/store/workspace";
import { statusLabel } from "../ui/StatusPill";

export function StatusBar() {
  const task = useWorkspace((s) => s.task);
  const revision = useWorkspace((s) => s.revision);
  const activePath = useWorkspace((s) => s.activePath);
  const cursor = useWorkspace((s) => s.cursor);
  const busy = useWorkspace((s) => s.busy);
  const lastTestRun = useWorkspace((s) => s.lastTestRun);
  const setPanel = useWorkspace((s) => s.setPanel);
  const tests = lastTestRun?.tests;

  return (
    <footer className="flex h-6 shrink-0 items-center gap-3 border-t border-ide-line bg-ide-base px-3 text-[11px] text-ide-muted">
      <span className="inline-flex items-center gap-1.5" title="Code runs in an isolated sandbox: no network, strict limits">
        <ShieldCheck size={12} className="text-ide-ok" /> Sandbox
      </span>
      {task?.progress && <span className="hidden sm:inline">{statusLabel(task.progress.status)}</span>}
      {busy && (
        <span className="inline-flex items-center gap-1.5 text-ide-text">
          <LoaderCircle size={11} className="animate-spin" />
          {busy === "run" ? "Running…" : busy === "test" ? "Running tests…" : "Submitting…"}
        </span>
      )}
      {tests && !busy && (
        <button type="button" onClick={() => setPanel("tests")} className="inline-flex items-center gap-1.5 hover:text-ide-text">
          {tests.failed + tests.errors === 0 ? (
            <CircleCheck size={11} className="text-ide-ok" />
          ) : (
            <CircleX size={11} className="text-ide-bad" />
          )}
          {tests.passed}/{tests.total} tests passing
        </button>
      )}
      <span className="ml-auto hidden md:inline">rev {revision}</span>
      {activePath && (
        <>
          <span className="hidden md:inline">
            Ln {cursor.line}, Col {cursor.column}
          </span>
          <span>{languageLabel(languageFor(activePath))}</span>
        </>
      )}
      <span className="hidden sm:inline">Python 3.11</span>
    </footer>
  );
}
