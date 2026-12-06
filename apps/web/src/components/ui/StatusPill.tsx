import type { TaskStatus } from "@/lib/types";

const STYLES: Record<TaskStatus, { label: string; dot: string; text: string }> = {
  not_started: { label: "Not started", dot: "bg-ide-dim", text: "text-ide-muted" },
  in_progress: { label: "In progress", dot: "bg-ide-warn", text: "text-ide-warn" },
  passing: { label: "Tests passing", dot: "bg-ide-ok", text: "text-ide-ok" },
  submitted: { label: "Submitted", dot: "bg-ide-accent", text: "text-ide-accent" },
};

export function StatusDot({ status }: { status: TaskStatus }) {
  return <span aria-hidden className={`inline-block size-1.5 shrink-0 rounded-full ${STYLES[status].dot}`} />;
}

export function StatusPill({ status }: { status: TaskStatus }) {
  const s = STYLES[status];
  return (
    <span className={`inline-flex items-center gap-1.5 text-[11px] font-medium ${s.text}`}>
      <StatusDot status={status} />
      {s.label}
    </span>
  );
}

export const statusLabel = (status: TaskStatus) => STYLES[status].label;
