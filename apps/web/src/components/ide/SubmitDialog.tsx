"use client";

import { useState } from "react";
import { CircleCheck, LoaderCircle } from "lucide-react";
import { ApiError } from "@/lib/api";
import type { SubmissionResult } from "@/lib/types";
import { isDirty, useWorkspace } from "@/store/workspace";
import { Button, Modal } from "../ui/Modal";

type Phase = { kind: "confirm" } | { kind: "submitting" } | { kind: "done"; result: SubmissionResult } | { kind: "error"; message: string };

export function SubmitDialog() {
  const open = useWorkspace((s) => s.submitOpen);
  return open ? <SubmitDialogContent /> : null;
}

function SubmitDialogContent() {
  const setOpen = useWorkspace((s) => s.setSubmitOpen);
  const task = useWorkspace((s) => s.task);
  const dirty = useWorkspace((s) => isDirty(s));
  const lastTestRun = useWorkspace((s) => s.lastTestRun);
  const [phase, setPhase] = useState<Phase>({ kind: "confirm" });

  const close = () => {
    if (phase.kind !== "submitting") setOpen(false);
  };

  const submit = async () => {
    setPhase({ kind: "submitting" });
    try {
      const result = await useWorkspace.getState().submit();
      if (result) setPhase({ kind: "done", result });
      else setPhase({ kind: "error", message: "Another job is running. Try again in a moment." });
    } catch (err) {
      setPhase({ kind: "error", message: err instanceof ApiError ? err.message : "Submission failed." });
    }
  };

  const tests = lastTestRun?.tests;

  return (
    <Modal
      open
      title={phase.kind === "done" ? "Submission received" : `Submit “${task?.title ?? "task"}”`}
      onClose={close}
      footer={
        phase.kind === "done" ? (
          <Button variant="primary" onClick={close}>Back to workspace</Button>
        ) : (
          <>
            <Button onClick={close} disabled={phase.kind === "submitting"}>Cancel</Button>
            <Button variant="primary" onClick={() => void submit()} disabled={phase.kind === "submitting"}>
              {phase.kind === "submitting" && <LoaderCircle size={12} className="animate-spin" />}
              {phase.kind === "submitting" ? "Submitting…" : phase.kind === "error" ? "Try again" : "Submit"}
            </Button>
          </>
        )
      }
    >
      {phase.kind === "done" ? (
        <div className="space-y-2">
          <p className="flex items-center gap-2 text-ide-ok">
            <CircleCheck size={15} /> Revision {phase.result.workspace_revision} submitted at{" "}
            {new Date(phase.result.submitted_at).toLocaleString()}.
          </p>
          {phase.result.public_tests && (
            <p className="text-ide-muted">
              Public tests on the submitted code: {phase.result.public_tests.passed}/{phase.result.public_tests.total} passing.
            </p>
          )}
          {phase.result.grading_status === "error" && (
            <p className="text-ide-warn">Your code was saved, but automatic grading could not run. Reviewers will grade it.</p>
          )}
          <p className="text-[12px] text-ide-dim">
            Submission ID <code className="font-mono">{phase.result.submission_id}</code>. You can keep working and submit
            again; the latest submission counts.
          </p>
        </div>
      ) : (
        <div className="space-y-2.5">
          <p>Your current workspace will be saved and submitted as an immutable snapshot for review.</p>
          <ul className="list-disc space-y-1 pl-5 text-ide-muted">
            {dirty && <li>Unsaved changes will be saved first.</li>}
            <li>
              {tests
                ? `Last test run: ${tests.passed}/${tests.total} public tests passing.`
                : "You haven't run the tests yet. Consider running them first."}
            </li>
            <li>Grading uses the original test files plus additional hidden tests.</li>
          </ul>
          {phase.kind === "error" && <p className="text-ide-bad">{phase.message}</p>}
        </div>
      )}
    </Modal>
  );
}
