"use client";

import { useWorkspace } from "@/store/workspace";
import { Explorer } from "./Explorer";
import { SearchView } from "./SearchView";
import { TaskView } from "./TaskView";

export function SideBar() {
  const view = useWorkspace((s) => s.sidebarView);
  return (
    <aside className="flex h-full flex-col bg-ide-side" aria-label="Side bar">
      {view === "explorer" && <Explorer />}
      {view === "search" && <SearchView />}
      {view === "task" && <TaskView />}
    </aside>
  );
}

export function SideBarHeader({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="flex h-9 shrink-0 items-center justify-between px-3">
      <h2 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ide-muted">{title}</h2>
      <div className="flex items-center gap-0.5">{children}</div>
    </div>
  );
}

export function IconButton({ label, onClick, children }: { label: string; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      onClick={onClick}
      className="rounded p-1 text-ide-muted transition-colors hover:bg-ide-raised hover:text-ide-text"
    >
      {children}
    </button>
  );
}
