"use client";

import { useMemo, useState } from "react";
import { ChevronRight, CircleCheck, CircleMinus, CircleX } from "lucide-react";
import { stripAnsi } from "@/lib/ansi";
import { fileFromClassname } from "@/lib/test-results";
import type { TestCase, TestSummary } from "@/lib/types";

interface Props {
  title: string;
  note: string;
  summary: TestSummary | null;
  failingOnly: boolean;
}

/** One group of graded test cases (public or hidden), grouped by file; failures expand to their details. */
export function TestCaseList({ title, note, summary, failingOnly }: Props) {
  const [open, setOpen] = useState<Record<string, boolean>>({});

  const groups = useMemo(() => {
    const map = new Map<string, TestCase[]>();
    for (const c of summary?.cases ?? []) {
      if (failingOnly && (c.status === "passed" || c.status === "skipped")) continue;
      const file = fileFromClassname(c.classname);
      map.set(file, [...(map.get(file) ?? []), c]);
    }
    return [...map.entries()];
  }, [summary, failingOnly]);

  const hasResults = summary !== null && summary.total > 0;
  const allPass = hasResults && summary.passed === summary.total;

  return (
    <section className="rounded-lg border border-ide-line bg-ide-side" aria-label={title}>
      <header className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-ide-line px-4 py-2.5">
        <h3 className="text-[13px] font-semibold text-ide-text">{title}</h3>
        {hasResults && (
          <span className={`text-[12px] ${allPass ? "text-ide-ok" : "text-ide-warn"}`}>
            {summary.passed}/{summary.total} passed
          </span>
        )}
        <span className="ml-auto text-[11.5px] text-ide-dim">{note}</span>
      </header>

      {!hasResults && <p className="px-4 py-3 text-[12.5px] text-ide-dim">No results recorded for this group.</p>}
      {hasResults && groups.length === 0 && (
        <p className="px-4 py-3 text-[12.5px] text-ide-dim">No failing tests in this group.</p>
      )}

      {groups.map(([file, cases]) => (
        <div key={file} className="py-1">
          <div className="flex items-center gap-2 px-4 py-1 text-[12px] text-ide-muted">
            <span className="font-mono">{file}</span>
            <span className="text-ide-dim">
              {cases.filter((c) => c.status === "passed").length}/{cases.length}
            </span>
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
                  {c.status === "passed" && <CircleCheck size={13} className="shrink-0 text-ide-ok" aria-label="passed" />}
                  {failed && <CircleX size={13} className="shrink-0 text-ide-bad" aria-label={c.status} />}
                  {c.status === "skipped" && <CircleMinus size={13} className="shrink-0 text-ide-warn" aria-label="skipped" />}
                  <span className={`truncate font-mono text-[12px] ${failed ? "text-ide-text" : "text-ide-muted"}`}>{c.name}</span>
                  {failed && c.message && (
                    <span className="min-w-0 flex-1 truncate text-[11.5px] text-[#ff9a9f]/80">{c.message.split("\n")[0]}</span>
                  )}
                  <span className="ml-auto shrink-0 text-[11px] text-ide-dim">{c.duration_ms > 0 ? `${c.duration_ms} ms` : ""}</span>
                  {failed && (
                    <ChevronRight size={12} className={`shrink-0 text-ide-dim transition-transform ${expanded ? "rotate-90" : ""}`} />
                  )}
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
    </section>
  );
}
