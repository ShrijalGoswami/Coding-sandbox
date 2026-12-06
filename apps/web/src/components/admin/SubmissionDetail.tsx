"use client";

import { useState } from "react";
import { stripAnsi } from "@/lib/ansi";
import { candidateName, hiddenScore, outcomeOf, overallScore, publicScore, scoreText, type Score } from "@/lib/admin";
import type { EvaluatorSubmission } from "@/lib/types";
import { OutcomeBadge } from "./OutcomeBadge";
import { TestCaseList } from "./TestCaseList";

type Tab = "tests" | "files" | "output";

interface Props {
  sub: EvaluatorSubmission;
  attempts: EvaluatorSubmission[]; // oldest first; the last one counts
  taskTitle: string;
  onSelect: (submissionId: string) => void;
}

export function formatWhen(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

/** Everything about one submission. Candidate content is always rendered as plain text. */
export function SubmissionDetail({ sub, attempts, taskTitle, onSelect }: Props) {
  const [tab, setTab] = useState<Tab>("tests");
  const [failingOnly, setFailingOnly] = useState(false);
  const files = [...sub.files].sort((a, b) => a.path.localeCompare(b.path));
  const [activePath, setActivePath] = useState<string | null>(files[0]?.path ?? null);
  const active = files.find((f) => f.path === activePath) ?? files[0] ?? null;
  const attemptNo = attempts.findIndex((a) => a.submission_id === sub.submission_id) + 1;

  return (
    <div className="flex min-h-full flex-col">
      <div className="border-b border-ide-line px-5 py-5 sm:px-6">
        <div className="flex flex-wrap items-start gap-3">
          <div className="min-w-0">
            <h2 className="truncate text-[18px] font-semibold text-[#eef0f4]">{candidateName(sub)}</h2>
            <p className="mt-1 text-[12.5px] text-ide-muted">
              {taskTitle} · submitted {formatWhen(sub.submitted_at)} · revision {sub.workspace_revision}
            </p>
            <p className="mt-1 break-all font-mono text-[11px] text-ide-dim">
              session {sub.session_id} · submission {sub.submission_id}
            </p>
          </div>
          <div className="ml-auto">
            <OutcomeBadge outcome={outcomeOf(sub)} />
          </div>
        </div>

        {attempts.length > 1 && (
          <div className="mt-3 flex flex-wrap items-center gap-1.5 text-[12px]" role="group" aria-label="Attempts">
            <span className="mr-1 text-ide-dim">Attempts</span>
            {attempts.map((a, i) => {
              const current = a.submission_id === sub.submission_id;
              const latest = i === attempts.length - 1;
              return (
                <button
                  key={a.submission_id}
                  type="button"
                  onClick={() => onSelect(a.submission_id)}
                  aria-pressed={current}
                  title={formatWhen(a.submitted_at)}
                  className={`rounded border px-2 py-0.5 ${current ? "border-ide-accent bg-ide-accent-soft text-ide-text" : "border-ide-line text-ide-muted hover:text-ide-text"}`}
                >
                  #{i + 1} · {scoreText(overallScore(a))}
                  {latest ? " · latest" : ""}
                </button>
              );
            })}
            {attemptNo !== attempts.length && (
              <span className="ml-1 text-ide-warn">Viewing an earlier attempt; the latest one counts.</span>
            )}
          </div>
        )}

        <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Tile label="Overall" score={overallScore(sub)} hint="public + hidden" />
          <Tile label="Public tests" score={publicScore(sub)} hint="the candidate saw these" />
          <Tile label="Hidden tests" score={hiddenScore(sub)} hint="evaluator only" />
          <div className="rounded-lg border border-ide-line bg-ide-side px-3.5 py-3">
            <div className="text-[11.5px] text-ide-dim">Files</div>
            <div className="mt-1 text-[20px] font-semibold text-[#eef0f4]">{files.length}</div>
            <div className="text-[11px] text-ide-dim">grading: {sub.grading_status}</div>
          </div>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-1 border-b border-ide-line px-4 sm:px-5" role="tablist">
        {(
          [
            ["tests", "Tests"],
            ["files", `Files (${files.length})`],
            ["output", "Grading output"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            onClick={() => setTab(id)}
            className={`-mb-px border-b-2 px-3 py-2 text-[12.5px] ${tab === id ? "border-ide-accent text-ide-text" : "border-transparent text-ide-muted hover:text-ide-text"}`}
          >
            {label}
          </button>
        ))}
        {tab === "tests" && (
          <label className="ml-auto flex items-center gap-1.5 text-[12px] text-ide-muted">
            <input type="checkbox" checked={failingOnly} onChange={(e) => setFailingOnly(e.target.checked)} className="accent-ide-accent" />
            Failing only
          </label>
        )}
      </div>

      <div className="flex-1 p-4 sm:p-5" role="tabpanel">
        {tab === "tests" && (
          <div className="flex flex-col gap-4">
            <TestCaseList title="Hidden tests" note="Evaluator only, never shown to the candidate" summary={sub.hidden_tests} failingOnly={failingOnly} />
            <TestCaseList title="Public tests" note="Original tests, restored before grading" summary={sub.public_test_cases} failingOnly={failingOnly} />
          </div>
        )}

        {tab === "files" && (
          files.length === 0 ? (
            <p className="text-[12.5px] text-ide-dim">This submission has no files.</p>
          ) : (
            <div className="grid overflow-hidden rounded-lg border border-ide-line md:grid-cols-[220px_minmax(0,1fr)]">
              <nav className="max-h-48 overflow-auto border-b border-ide-line bg-ide-side py-1 md:max-h-[70vh] md:border-b-0 md:border-r" aria-label="Submitted files">
                {files.map((f) => (
                  <button
                    key={f.path}
                    type="button"
                    onClick={() => setActivePath(f.path)}
                    aria-current={active?.path === f.path ? "true" : undefined}
                    className={`block w-full truncate px-3 py-1 text-left font-mono text-[12px] ${active?.path === f.path ? "bg-ide-active text-ide-text" : "text-ide-muted hover:bg-ide-raised hover:text-ide-text"}`}
                  >
                    {f.path}
                  </button>
                ))}
              </nav>
              {active && <CodeView path={active.path} content={active.content} />}
            </div>
          )
        )}

        {tab === "output" && (
          <pre className="max-h-[70vh] overflow-auto whitespace-pre-wrap rounded-lg border border-ide-line bg-ide-base p-3 font-mono text-[12px] leading-[1.55] text-ide-text">
            {stripAnsi(sub.grading_output).trim() || "No grading output was recorded."}
          </pre>
        )}
      </div>
    </div>
  );
}

function Tile({ label, score, hint }: { label: string; score: Score | null; hint: string }) {
  const tone = !score || score.total === 0 ? "text-ide-muted" : score.passed === score.total ? "text-ide-ok" : "text-ide-warn";
  return (
    <div className="rounded-lg border border-ide-line bg-ide-side px-3.5 py-3">
      <div className="text-[11.5px] text-ide-dim">{label}</div>
      <div className={`mt-1 text-[20px] font-semibold ${tone}`}>{scoreText(score)}</div>
      <div className="text-[11px] text-ide-dim">{hint}</div>
    </div>
  );
}

function CodeView({ path, content }: { path: string; content: string }) {
  const lines = content.split("\n");
  return (
    <div className="min-w-0 bg-ide-editor">
      <div className="border-b border-ide-line px-3 py-1.5 font-mono text-[11.5px] text-ide-muted">
        {path} · {lines.length} lines
      </div>
      <pre className="max-h-[70vh] overflow-auto py-2 font-mono text-[12px] leading-[1.6] text-ide-text">
        <code>
          {lines.map((line, i) => (
            <span key={i} className="flex">
              <span className="w-12 shrink-0 select-none pr-4 text-right text-ide-dim">{i + 1}</span>
              <span className="whitespace-pre pr-4">{line || " "}</span>
            </span>
          ))}
        </code>
      </pre>
    </div>
  );
}
