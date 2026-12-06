"use client";

import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Circle, CircleCheck, Clock, FlaskConical, Play, RotateCcw, Send } from "lucide-react";
import { api } from "@/lib/api";
import type { SubmissionResult } from "@/lib/types";
import { useWorkspace } from "@/store/workspace";
import { Button, ConfirmDialog } from "../ui/Modal";
import { StatusPill } from "../ui/StatusPill";
import { SideBarHeader } from "./SideBar";

export function TaskView() {
  const task = useWorkspace((s) => s.task);
  const busy = useWorkspace((s) => s.busy);
  const lastTestRun = useWorkspace((s) => s.lastTestRun);
  const lastSubmission = useWorkspace((s) => s.lastSubmission);
  const runTask = useWorkspace((s) => s.runTask);
  const setSubmitOpen = useWorkspace((s) => s.setSubmitOpen);
  const [confirmReset, setConfirmReset] = useState(false);
  const [submissions, setSubmissions] = useState<SubmissionResult[]>([]);

  useEffect(() => {
    if (!task) return;
    api.listSubmissions(task.id).then((r) => setSubmissions(r.items)).catch(() => undefined);
  }, [task, lastSubmission]);

  if (!task) return null;
  const tests = lastTestRun?.tests;
  const allPassing = !!tests && tests.total > 0 && tests.failed + tests.errors === 0;
  const latest = submissions[0];

  return (
    <div className="flex h-full min-h-0 flex-col">
      <SideBarHeader title="Task" />
      <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-6">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-ide-dim">
          <span className="rounded bg-ide-raised px-1.5 py-0.5 uppercase tracking-wide text-ide-muted">{task.type}</span>
          <span>{task.difficulty}</span>
          <span className="inline-flex items-center gap-1"><Clock size={11} /> ~{task.estimated_minutes} min</span>
          {task.progress && <span className="ml-auto"><StatusPill status={task.progress.status} /></span>}
        </div>
        <h1 className="mt-2 text-[15px] font-semibold leading-snug text-[#eef0f4]">{task.title}</h1>
        <p className="mt-1 text-[12.5px] leading-relaxed text-ide-muted">{task.summary}</p>

        <div className="mt-3 flex flex-wrap gap-1.5">
          <Button onClick={() => void runTask("run")} disabled={!!busy} title={task.run_label}>
            <Play size={12} className="text-ide-ok" /> Run
          </Button>
          <Button onClick={() => void runTask("test")} disabled={!!busy}>
            <FlaskConical size={12} className="text-[#b48ef5]" /> Run tests
          </Button>
          <Button variant="primary" onClick={() => setSubmitOpen(true)} disabled={!!busy}>
            <Send size={12} /> Submit
          </Button>
        </div>

        <section className="mt-5">
          <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.08em] text-ide-muted">Completion criteria</h2>
          <ul className="space-y-1.5">
            {task.acceptance_criteria.map((c) => {
              const isTestsCriterion = /public tests pass/i.test(c);
              const done = isTestsCriterion && allPassing;
              return (
                <li key={c} className="flex gap-2 text-[12.5px] leading-snug">
                  {done ? <CircleCheck size={14} className="mt-px shrink-0 text-ide-ok" /> : <Circle size={14} className="mt-px shrink-0 text-ide-dim" />}
                  <span className={done ? "text-ide-muted" : ""}>{c}</span>
                </li>
              );
            })}
          </ul>
          {tests && (
            <p className={`mt-2 text-[12px] ${allPassing ? "text-ide-ok" : "text-ide-muted"}`}>
              Last test run: {tests.passed}/{tests.total} passing
            </p>
          )}
          {latest && (
            <p className="mt-1 text-[12px] text-ide-accent">
              Submitted {new Date(latest.submitted_at).toLocaleString()} (revision {latest.workspace_revision})
              {submissions.length > 1 ? ` · ${submissions.length} submissions` : ""}
            </p>
          )}
        </section>

        <section className="mt-5 border-t border-ide-line pt-4">
          <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.08em] text-ide-muted">Brief</h2>
          <div className="prose-ide text-[12.5px]">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{task.instructions.replace(/^# .*\n/, "")}</ReactMarkdown>
          </div>
        </section>

        <section className="mt-6 border-t border-ide-line pt-4">
          <Button variant="ghost" onClick={() => setConfirmReset(true)} disabled={!!busy}>
            <RotateCcw size={12} /> Reset workspace to starter files
          </Button>
        </section>
      </div>
      <ConfirmDialog
        open={confirmReset}
        title="Reset workspace"
        message="This replaces every file with the original starter version. Your current changes will be lost (past submissions are kept)."
        confirmLabel="Reset"
        danger
        onCancel={() => setConfirmReset(false)}
        onConfirm={() => {
          setConfirmReset(false);
          void useWorkspace.getState().resetWorkspace();
        }}
      />
    </div>
  );
}
