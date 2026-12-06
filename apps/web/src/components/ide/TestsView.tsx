"use client";

import { useMemo, useState } from "react";
import { ChevronRight, CircleCheck, CircleMinus, CircleX, FlaskConical, LoaderCircle, Play } from "lucide-react";
import { stripAnsi } from "@/lib/ansi";
import type { TestCase } from "@/lib/types";
import { useWorkspace } from "@/store/workspace";

function fileFromClassname(classname: string): string {
  // pytest classname: "tests.test_pricing" or "tests.test_pricing.TestClass"
  const parts = classname.split(".");
  const idx = parts.findIndex((p) => p.startsWith("test_"));
  return idx >= 0 ? parts.slice(0, idx + 1).join("/") + ".py" : classname || "tests";
}

export function TestsView() {
  const run = useWorkspace((s) => s.lastTestRun);
  const busy = useWorkspace((s) => s.busy);
  const runTask = useWorkspace((s) => s.runTask);
  const [filter, setFilter] = useState<"all" | "failing">("all");
  const [open, setOpen] = useState<Record<string, boolean>>({});

  const groups = useMemo(() => {
    const map = new Map<string, TestCase[]>();
    for (const c of run?.tests?.cases ?? []) {
      if (filter === "failing" && (c.status === "passed" || c.status === "skipped")) continue;
      const file = fileFromClassname(c.classname);
      map.set(file, [...(map.get(file) ?? []), c]);
    }
    return [...map.entries()];
  }, [run, filter]);

  if (!run) {
    return (
      <div className="flex h-full flex-col items-start gap-3 p-4 text-[12.5px] text-ide-dim">
        <p>{busy === "test" ? "Running tests…" : "No test results yet."}</p>
        <button type="button" disabled={!!busy} onClick={() => void runTask("test")}
          className="inline-flex items-center gap-1.5 rounded border border-ide-line bg-ide-raised px-2.5 py-1 text-ide-text hover:bg-ide-active disabled:opacity-60">
          <FlaskConical size={12} className="text-[#b48ef5]" /> Run tests
        </button>
      </div>
    );
  }

  const t = run.tests;
  const couldNotRun = !t || t.total === 0 || run.status !== "completed";

  return (
    <div className="flex h-full flex-col">
      <div className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-1 border-b border-ide-line px-4 py-2 text-[12px]">
        {t && t.total > 0 ? (
          <>
            <span className="inline-flex items-center gap-1.5 text-ide-ok"><CircleCheck size={13} /> {t.passed} passed</span>
            <span className={`inline-flex items-center gap-1.5 ${t.failed ? "text-ide-bad" : "text-ide-dim"}`}><CircleX size={13} /> {t.failed} failed</span>
            {t.errors > 0 && <span className="inline-flex items-center gap-1.5 text-ide-bad"><CircleX size={13} /> {t.errors} errors</span>}
            {t.skipped > 0 && <span className="inline-flex items-center gap-1.5 text-ide-warn"><CircleMinus size={13} /> {t.skipped} skipped</span>}
            <span className="text-ide-dim">{run.duration_ms ?? 0} ms · rev {run.workspace_revision}{run.target ? ` · ${run.target}` : ""}</span>
          </>
        ) : (
          <span className="text-ide-warn">Tests could not run</span>
        )}
        <span className="ml-auto flex items-center gap-1">
          {(["all", "failing"] as const).map((f) => (
            <button key={f} type="button" onClick={() => setFilter(f)} aria-pressed={filter === f}
              className={`rounded px-2 py-0.5 text-[11.5px] ${filter === f ? "bg-ide-active text-ide-text" : "text-ide-muted hover:text-ide-text"}`}>
              {f === "all" ? "All" : "Failing"}
            </button>
          ))}
          <button type="button" disabled={!!busy} onClick={() => void runTask("test")} title="Run all tests"
            className="ml-1 inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11.5px] text-ide-muted hover:bg-ide-raised hover:text-ide-text disabled:opacity-50">
            {busy === "test" ? <LoaderCircle size={11} className="animate-spin" /> : <Play size={11} />} Re-run
          </button>
        </span>
      </div>

      <div className="min-h-0 flex-1 overflow-auto py-1">
        {couldNotRun && (
          <div className="px-4 py-2 text-[12.5px]">
            <p className="text-ide-muted">
              {run.status === "timed_out"
                ? "The test run hit the time limit. Look for an infinite loop or a blocking call."
                : "pytest could not collect or run the tests. This is usually a syntax or import error:"}
            </p>
            <pre className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap rounded border border-ide-line bg-ide-base p-2 font-mono text-[12px] text-[#ff9a9f]">
              {stripAnsi((run.stdout + "\n" + run.stderr).trim()).slice(-6000) || "No output."}
            </pre>
          </div>
        )}
        {groups.map(([file, cases]) => (
          <div key={file}>
            <div className="flex items-center gap-2 px-4 py-1 text-[12px] text-ide-muted">
              <span className="font-mono">{file}</span>
              <span className="text-ide-dim">{cases.filter((c) => c.status === "passed").length}/{cases.length}</span>
              {file.startsWith("tests/") && (
                <button type="button" disabled={!!busy} onClick={() => void runTask("test", file)} title={`Run ${file}`}
                  className="rounded p-0.5 text-ide-dim hover:bg-ide-raised hover:text-ide-text disabled:opacity-50">
                  <Play size={11} />
                </button>
              )}
            </div>
            {cases.map((c) => {
              const key = `${c.classname}::${c.name}`;
              const failed = c.status === "failed" || c.status === "error";
              const expanded = open[key] ?? false;
              return (
                <div key={key}>
                  <button
                    type="button"
                    onClick={() => failed && setOpen((o) => ({ ...o, [key]: !expanded }))}
                    aria-expanded={failed ? expanded : undefined}
                    className={`flex w-full items-center gap-2 py-[3px] pl-7 pr-4 text-left text-[12.5px] ${failed ? "hover:bg-ide-raised/60" : "cursor-default"}`}
                  >
                    {c.status === "passed" && <CircleCheck size={13} className="shrink-0 text-ide-ok" />}
                    {failed && <CircleX size={13} className="shrink-0 text-ide-bad" />}
                    {c.status === "skipped" && <CircleMinus size={13} className="shrink-0 text-ide-warn" />}
                    <span className={`truncate font-mono text-[12px] ${failed ? "text-ide-text" : "text-ide-muted"}`}>{c.name}</span>
                    {failed && c.message && <span className="min-w-0 flex-1 truncate text-[11.5px] text-[#ff9a9f]/80">{c.message.split("\n")[0]}</span>}
                    <span className="ml-auto shrink-0 text-[11px] text-ide-dim">{c.duration_ms} ms</span>
                    {failed && <ChevronRight size={12} className={`shrink-0 text-ide-dim transition-transform ${expanded ? "rotate-90" : ""}`} />}
                  </button>
                  {failed && expanded && (
                    <pre className="mx-7 mb-2 max-h-80 overflow-auto whitespace-pre-wrap rounded border border-ide-line bg-ide-base p-2 font-mono text-[11.5px] leading-[1.5] text-[#f0c4c6]">
                      {stripAnsi(c.details || c.message)}
                    </pre>
                  )}
                </div>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}
