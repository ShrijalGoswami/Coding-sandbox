"use client";

import { stripAnsi } from "@/lib/ansi";
import { useWorkspace } from "@/store/workspace";

export function OutputView() {
  const run = useWorkspace((s) => s.lastRun);
  const busy = useWorkspace((s) => s.busy);
  if (!run) {
    return <p className="p-4 text-[12.5px] text-ide-dim">{busy ? "Running…" : "Run your code to see its output here."}</p>;
  }
  const statusText =
    run.status === "timed_out" ? "Timed out" : run.status === "failed" ? "Sandbox error" : run.exit_code === 0 ? "Exited with code 0" : `Exited with code ${run.exit_code}`;
  const statusCls = run.status === "completed" && run.exit_code === 0 ? "text-ide-ok" : run.status === "timed_out" ? "text-ide-warn" : "text-ide-bad";
  return (
    <div className="h-full overflow-auto px-4 py-3 font-mono text-[12.5px] leading-[1.55]">
      <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-1 font-sans text-[11.5px] text-ide-muted">
        <span className="font-medium text-ide-text">{run.mode === "test" ? (run.target ? `pytest ${run.target}` : "pytest") : "run"}</span>
        <span className={statusCls}>{statusText}</span>
        <span>{run.duration_ms ?? 0} ms</span>
        <span>revision {run.workspace_revision}</span>
        {run.limits_hit.length > 0 && <span className="text-ide-warn">limits: {run.limits_hit.join(", ")}</span>}
        <span className="ml-auto text-ide-dim">{new Date(run.created_at).toLocaleTimeString()}</span>
      </div>
      {run.stdout && <pre className="whitespace-pre-wrap break-words text-ide-text">{stripAnsi(run.stdout)}</pre>}
      {run.stderr && <pre className="mt-2 whitespace-pre-wrap break-words text-[#ff9a9f]">{stripAnsi(run.stderr)}</pre>}
      {!run.stdout && !run.stderr && <p className="font-sans text-ide-dim">No output.</p>}
      {(run.stdout_truncated || run.stderr_truncated) && <p className="mt-2 font-sans text-[11.5px] text-ide-warn">Output truncated at the sandbox limit (64 KB).</p>}
    </div>
  );
}
