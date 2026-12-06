"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ChevronDown, CodeXml, FlaskConical, LoaderCircle, Play, Search, Send } from "lucide-react";
import { useWorkspace } from "@/store/workspace";
import { StatusDot, StatusPill } from "../ui/StatusPill";
import { SaveIndicator } from "./SaveIndicator";

export function TitleBar() {
  const task = useWorkspace((s) => s.task);
  const tasks = useWorkspace((s) => s.tasks);
  const busy = useWorkspace((s) => s.busy);
  const runTask = useWorkspace((s) => s.runTask);
  const setSubmitOpen = useWorkspace((s) => s.setSubmitOpen);
  const setQuickOpen = useWorkspace((s) => s.setQuickOpen);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const router = useRouter();

  useEffect(() => {
    if (!menuOpen) return;
    const close = (e: MouseEvent) => {
      if (!menuRef.current?.contains(e.target as Node)) setMenuOpen(false);
    };
    window.addEventListener("mousedown", close);
    return () => window.removeEventListener("mousedown", close);
  }, [menuOpen]);

  if (!task) return null;
  const index = tasks.findIndex((t) => t.id === task.id);

  return (
    <header className="flex h-10 shrink-0 items-center gap-2 border-b border-ide-line bg-ide-base px-2 text-[12px]">
      <Link href="/" className="flex items-center gap-1.5 rounded px-1.5 py-1 text-ide-muted hover:text-ide-text" aria-label="All tasks">
        <CodeXml size={16} className="text-ide-accent" />
        <span className="hidden font-medium sm:inline">SDE Sandbox</span>
      </Link>
      <span className="text-ide-dim">/</span>

      <div className="relative min-w-0" ref={menuRef}>
        <button
          type="button"
          onClick={() => setMenuOpen((o) => !o)}
          aria-haspopup="menu"
          aria-expanded={menuOpen}
          className="flex max-w-[46vw] items-center gap-1.5 rounded px-2 py-1 hover:bg-ide-raised"
        >
          <span className="text-ide-dim">Task {index + 1}</span>
          <span className="truncate font-medium text-ide-text">{task.title}</span>
          <ChevronDown size={13} className="shrink-0 text-ide-muted" />
        </button>
        {menuOpen && (
          <div role="menu" className="animate-fade-in absolute left-0 top-full z-40 mt-1 w-80 overflow-hidden rounded-md border border-ide-line bg-ide-side py-1 shadow-xl shadow-black/50">
            {tasks.map((t, i) => (
              <button
                key={t.id}
                role="menuitem"
                type="button"
                onClick={() => {
                  setMenuOpen(false);
                  if (t.id !== task.id) {
                    void useWorkspace.getState().save().finally(() => router.push(`/workspace/${t.id}`));
                  }
                }}
                className={`flex w-full flex-col gap-0.5 px-3 py-2 text-left hover:bg-ide-raised ${t.id === task.id ? "bg-ide-active/60" : ""}`}
              >
                <span className="flex items-center gap-2 text-[12.5px] text-ide-text">
                  {t.progress && <StatusDot status={t.progress.status} />}
                  Task {i + 1}: {t.title}
                </span>
                <span className="pl-3.5">{t.progress && <StatusPill status={t.progress.status} />}</span>
              </button>
            ))}
          </div>
        )}
      </div>

      <button
        type="button"
        onClick={() => setQuickOpen(true)}
        className="mx-auto hidden h-6 w-64 items-center gap-2 rounded border border-ide-line bg-ide-side px-2 text-ide-dim hover:border-[#343a46] hover:text-ide-muted lg:flex"
      >
        <Search size={12} />
        <span>Go to file</span>
        <kbd className="ml-auto font-mono text-[10.5px]">Ctrl P</kbd>
      </button>

      <div className="ml-auto flex items-center gap-1.5 lg:ml-0">
        <SaveIndicator />
        <ToolbarButton
          label="Run"
          title={`Run ${task.run_label} (Ctrl+Enter)`}
          busy={busy === "run"}
          disabled={!!busy}
          onClick={() => void runTask("run")}
          icon={<Play size={13} className="text-ide-ok" />}
        />
        <ToolbarButton
          label="Test"
          title="Run the test suite (Ctrl+Shift+Enter)"
          busy={busy === "test"}
          disabled={!!busy}
          onClick={() => void runTask("test")}
          icon={<FlaskConical size={13} className="text-[#b48ef5]" />}
        />
        <button
          type="button"
          onClick={() => setSubmitOpen(true)}
          disabled={!!busy}
          className="inline-flex h-7 items-center gap-1.5 rounded bg-ide-accent px-3 font-medium text-white transition-colors hover:bg-[#5d99ff] disabled:opacity-60"
        >
          {busy === "submit" ? <LoaderCircle size={13} className="animate-spin" /> : <Send size={13} />}
          <span className="hidden sm:inline">Submit</span>
        </button>
      </div>
    </header>
  );
}

function ToolbarButton({
  label, title, icon, busy, disabled, onClick,
}: { label: string; title: string; icon: React.ReactNode; busy: boolean; disabled: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      title={title}
      aria-label={title}
      onClick={onClick}
      disabled={disabled}
      className="inline-flex h-7 items-center gap-1.5 rounded border border-ide-line bg-ide-side px-2.5 text-ide-text transition-colors hover:bg-ide-raised disabled:opacity-60"
    >
      {busy ? <LoaderCircle size={13} className="animate-spin text-ide-muted" /> : icon}
      <span className="hidden sm:inline">{label}</span>
    </button>
  );
}
