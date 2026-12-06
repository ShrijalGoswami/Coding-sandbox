import type { Outcome } from "@/lib/admin";

const STYLES: Record<Outcome, { label: string; cls: string }> = {
  passing: { label: "All tests pass", cls: "border-ide-ok/40 text-ide-ok" },
  failing: { label: "Tests failing", cls: "border-ide-warn/40 text-ide-warn" },
  error: { label: "Grading error", cls: "border-ide-bad/40 text-ide-bad" },
  pending: { label: "Not graded", cls: "border-ide-line text-ide-muted" },
};

export function OutcomeBadge({ outcome }: { outcome: Outcome }) {
  const s = STYLES[outcome];
  return (
    <span className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-px text-[11px] font-medium ${s.cls}`}>
      <span aria-hidden className="size-1.5 rounded-full bg-current" />
      {s.label}
    </span>
  );
}
