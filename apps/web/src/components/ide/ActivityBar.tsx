"use client";

import { Files, ListChecks, Search, SquareTerminal } from "lucide-react";
import { useWorkspace, type SidebarView } from "@/store/workspace";

const ITEMS: { view: SidebarView; label: string; shortcut: string; icon: React.ReactNode }[] = [
  { view: "task", label: "Task instructions", shortcut: "", icon: <ListChecks size={19} /> },
  { view: "explorer", label: "Explorer", shortcut: " (Ctrl+Shift+E)", icon: <Files size={19} /> },
  { view: "search", label: "Search", shortcut: " (Ctrl+Shift+F)", icon: <Search size={19} /> },
];

export function ActivityBar() {
  const sidebarView = useWorkspace((s) => s.sidebarView);
  const sidebarOpen = useWorkspace((s) => s.sidebarOpen);
  const setSidebar = useWorkspace((s) => s.setSidebar);
  const panelOpen = useWorkspace((s) => s.panelOpen);
  const togglePanel = useWorkspace((s) => s.togglePanel);

  return (
    <nav aria-label="Views" className="flex w-11 shrink-0 flex-col items-center gap-1 border-r border-ide-line bg-ide-base py-2">
      {ITEMS.map((item) => {
        const active = sidebarOpen && sidebarView === item.view;
        return (
          <button
            key={item.view}
            type="button"
            title={item.label + item.shortcut}
            aria-label={item.label}
            aria-pressed={active}
            onClick={() => setSidebar(item.view)}
            className={`relative flex size-9 items-center justify-center rounded transition-colors ${
              active ? "text-ide-text" : "text-ide-dim hover:text-ide-muted"
            }`}
          >
            {active && <span className="absolute left-[-4px] top-1.5 h-6 w-0.5 rounded-full bg-ide-accent" />}
            {item.icon}
          </button>
        );
      })}
      <button
        type="button"
        title="Toggle panel (Ctrl+J)"
        aria-label="Toggle terminal panel"
        aria-pressed={panelOpen}
        onClick={togglePanel}
        className={`mt-auto flex size-9 items-center justify-center rounded transition-colors ${panelOpen ? "text-ide-muted" : "text-ide-dim hover:text-ide-muted"}`}
      >
        <SquareTerminal size={18} />
      </button>
    </nav>
  );
}
