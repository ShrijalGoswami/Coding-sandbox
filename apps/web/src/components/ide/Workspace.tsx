"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Group, Panel, Separator } from "react-resizable-panels";
import { LoaderCircle } from "lucide-react";
import { ApiError } from "@/lib/api";
import { clearSession, getStoredSession } from "@/lib/session";
import { isDirty, persistUi, useWorkspace } from "@/store/workspace";
import { ActivityBar } from "./ActivityBar";
import { BottomPanel } from "./BottomPanel";
import { ConflictBanner } from "./ConflictBanner";
import { EditorArea } from "./EditorArea";
import { QuickOpen } from "./QuickOpen";
import { SideBar } from "./SideBar";
import { StatusBar } from "./StatusBar";
import { SubmitDialog } from "./SubmitDialog";
import { TitleBar } from "./TitleBar";

function useIsNarrow(breakpoint = 900): boolean {
  const [narrow, setNarrow] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia(`(max-width: ${breakpoint}px)`);
    const update = () => setNarrow(mq.matches);
    update();
    mq.addEventListener("change", update);
    return () => mq.removeEventListener("change", update);
  }, [breakpoint]);
  return narrow;
}

export function Workspace({ taskId }: { taskId: string }) {
  const router = useRouter();
  const status = useWorkspace((s) => s.status);
  const loadError = useWorkspace((s) => s.loadError);
  const sidebarOpen = useWorkspace((s) => s.sidebarOpen);
  const panelOpen = useWorkspace((s) => s.panelOpen);
  const narrow = useIsNarrow();

  // Session + task loading
  useEffect(() => {
    if (!getStoredSession()) {
      router.replace("/");
      return;
    }
    useWorkspace
      .getState()
      .load(taskId)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) {
          clearSession();
          router.replace("/");
        }
      });
  }, [taskId, router]);

  // Collapse the sidebar by default on small screens
  useEffect(() => {
    if (narrow) useWorkspace.setState({ sidebarOpen: false });
  }, [narrow]);

  // Persist tabs / expanded folders per task
  useEffect(() => useWorkspace.subscribe((s) => persistUi(s)), []);

  // Warn before leaving with unsaved changes
  useEffect(() => {
    const onBeforeUnload = (e: BeforeUnloadEvent) => {
      if (isDirty(useWorkspace.getState())) {
        e.preventDefault();
      }
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, []);

  // Global keyboard shortcuts (capture phase so they also work inside Monaco)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const mod = e.ctrlKey || e.metaKey;
      if (!mod) return;
      const s = useWorkspace.getState();
      const key = e.key.toLowerCase();
      let handled = true;
      if (key === "s" && !e.shiftKey) void s.save();
      else if (key === "enter" && e.shiftKey) void s.runTask("test");
      else if (key === "enter") void s.runTask("run");
      else if (key === "p" && !e.shiftKey) s.setQuickOpen(true);
      else if (key === "b" && !e.shiftKey) s.toggleSidebar();
      else if (key === "j" || key === "`") s.togglePanel();
      else if (key === "f" && e.shiftKey) s.setSidebar("search");
      else if (key === "e" && e.shiftKey) s.setSidebar("explorer");
      else handled = false;
      if (handled) {
        e.preventDefault();
        e.stopPropagation();
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, []);

  if (status === "error") {
    return (
      <FullScreenMessage>
        <p className="text-ide-bad">{loadError ?? "Could not load the workspace."}</p>
        <div className="mt-4 flex gap-2">
          <button className="rounded bg-ide-raised px-3 py-1.5 text-[12px] hover:bg-ide-active" onClick={() => void useWorkspace.getState().load(taskId)}>
            Retry
          </button>
          <button className="rounded px-3 py-1.5 text-[12px] text-ide-muted hover:text-ide-text" onClick={() => router.push("/")}>
            Back to tasks
          </button>
        </div>
      </FullScreenMessage>
    );
  }

  if (status !== "ready") {
    return (
      <FullScreenMessage>
        <LoaderCircle className="animate-spin text-ide-accent" size={20} />
        <p className="mt-3 text-ide-muted">Opening workspace…</p>
        <p className="mt-1 text-[12px] text-ide-dim">Free-tier servers may take up to a minute to wake up.</p>
      </FullScreenMessage>
    );
  }

  const editorAndPanel = (
    <Group orientation="vertical" id="ide-vertical">
      <Panel id="editor" minSize={120}>
        <div className="flex h-full flex-col">
          <ConflictBanner />
          <EditorArea />
        </div>
      </Panel>
      {panelOpen && (
        <>
          <Separator />
          <Panel id="panel" defaultSize="32%" minSize={90}>
            <BottomPanel />
          </Panel>
        </>
      )}
    </Group>
  );

  return (
    <div className="flex h-dvh flex-col overflow-hidden bg-ide-editor">
      <TitleBar />
      <div className="flex min-h-0 flex-1">
        <ActivityBar />
        <div className="relative min-w-0 flex-1">
          {narrow ? (
            <>
              {editorAndPanel}
              {sidebarOpen && (
                <div className="absolute inset-y-0 left-0 z-30 w-[min(320px,85vw)] border-r border-ide-line shadow-2xl shadow-black/60">
                  <SideBar />
                </div>
              )}
            </>
          ) : (
            <Group orientation="horizontal" id="ide-horizontal">
              {sidebarOpen && (
                <>
                  <Panel id="sidebar" defaultSize={300} minSize={200} maxSize="50%">
                    <SideBar />
                  </Panel>
                  <Separator />
                </>
              )}
              <Panel id="main" minSize={320}>
                {editorAndPanel}
              </Panel>
            </Group>
          )}
        </div>
      </div>
      <StatusBar />
      <QuickOpen />
      <SubmitDialog />
    </div>
  );
}

function FullScreenMessage({ children }: { children: React.ReactNode }) {
  return <div className="flex h-dvh flex-col items-center justify-center bg-ide-base text-[13px]">{children}</div>;
}
