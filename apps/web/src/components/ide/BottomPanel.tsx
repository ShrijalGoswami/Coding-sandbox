"use client";

import { Ban, X } from "lucide-react";
import { terminalBus } from "@/lib/events";
import { useWorkspace, type PanelTab } from "@/store/workspace";
import { OutputView } from "./OutputView";
import { TerminalView } from "./TerminalView";
import { TestsView } from "./TestsView";

export function BottomPanel() {
  const tab = useWorkspace((s) => s.panelTab);
  const setPanel = useWorkspace((s) => s.setPanel);
  const togglePanel = useWorkspace((s) => s.togglePanel);
  const tests = useWorkspace((s) => s.lastTestRun?.tests);
  const lastRun = useWorkspace((s) => s.lastRun);

  const failing = tests ? tests.failed + tests.errors : 0;
  const tabs: { id: PanelTab; label: string; badge?: React.ReactNode }[] = [
    { id: "terminal", label: "Terminal" },
    {
      id: "output",
      label: "Output",
      badge: lastRun && lastRun.status !== "completed" ? <span className="size-1.5 rounded-full bg-ide-warn" /> : null,
    },
    {
      id: "tests",
      label: "Tests",
      badge: tests ? (
        <span className={`rounded-full px-1.5 text-[10px] font-semibold ${failing ? "bg-ide-bad/20 text-[#ff9a9f]" : "bg-ide-ok/15 text-ide-ok"}`}>
          {failing ? failing : tests.passed}
        </span>
      ) : null,
    },
  ];

  return (
    <section className="flex h-full flex-col border-t border-ide-line bg-ide-side" aria-label="Panel">
      <div className="flex h-8 shrink-0 items-center gap-1 px-2">
        <div role="tablist" className="flex h-full items-center gap-1">
          {tabs.map((t) => (
            <button
              key={t.id}
              role="tab"
              type="button"
              aria-selected={tab === t.id}
              onClick={() => setPanel(t.id)}
              className={`relative flex h-full items-center gap-1.5 px-2 text-[11px] font-medium uppercase tracking-[0.06em] transition-colors ${
                tab === t.id ? "text-ide-text" : "text-ide-dim hover:text-ide-muted"
              }`}
            >
              {t.label}
              {t.badge}
              {tab === t.id && <span className="absolute inset-x-2 bottom-0 h-px bg-ide-accent" />}
            </button>
          ))}
        </div>
        <div className="ml-auto flex items-center gap-0.5">
          {tab === "terminal" && (
            <button type="button" title="Clear terminal" aria-label="Clear terminal" onClick={() => terminalBus.emit({ type: "info", message: "\u0000clear" })}
              className="rounded p-1 text-ide-muted hover:bg-ide-raised hover:text-ide-text">
              <Ban size={13} />
            </button>
          )}
          <button type="button" title="Close panel (Ctrl+J)" aria-label="Close panel" onClick={togglePanel}
            className="rounded p-1 text-ide-muted hover:bg-ide-raised hover:text-ide-text">
            <X size={14} />
          </button>
        </div>
      </div>
      <div className="relative min-h-0 flex-1">
        <div className={tab === "terminal" ? "absolute inset-0" : "invisible absolute inset-0"}>
          <TerminalView visible={tab === "terminal"} />
        </div>
        {tab === "output" && <OutputView />}
        {tab === "tests" && <TestsView />}
      </div>
    </section>
  );
}
