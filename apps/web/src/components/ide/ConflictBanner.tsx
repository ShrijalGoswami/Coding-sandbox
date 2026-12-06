"use client";

import { useState } from "react";
import { CloudOff } from "lucide-react";
import { useWorkspace } from "@/store/workspace";

export function ConflictBanner() {
  const saveState = useWorkspace((s) => s.saveState);
  const restoredDraft = useWorkspace((s) => s.restoredDraft);
  const resolveConflict = useWorkspace((s) => s.resolveConflict);
  const [dismissedDraft, setDismissedDraft] = useState(false);
  const [working, setWorking] = useState(false);

  if (saveState === "conflict") {
    const act = async (choice: "reload" | "overwrite") => {
      setWorking(true);
      try {
        await resolveConflict(choice);
      } finally {
        setWorking(false);
      }
    };
    return (
      <div role="alert" className="flex flex-wrap items-center gap-3 border-b border-ide-bad/40 bg-ide-bad/10 px-3 py-1.5 text-[12px]">
        <CloudOff size={13} className="text-ide-bad" />
        <span>This workspace was saved from another tab or device. Choose which version to keep.</span>
        <span className="ml-auto flex gap-2">
          <button disabled={working} onClick={() => void act("reload")} className="rounded px-2 py-0.5 text-ide-muted hover:bg-ide-raised hover:text-ide-text">
            Load saved version
          </button>
          <button disabled={working} onClick={() => void act("overwrite")} className="rounded bg-ide-raised px-2 py-0.5 hover:bg-ide-active">
            Keep my changes
          </button>
        </span>
      </div>
    );
  }
  if (restoredDraft && !dismissedDraft) {
    return (
      <div role="status" className="flex items-center gap-3 border-b border-ide-line bg-ide-accent-soft px-3 py-1.5 text-[12px]">
        <span>Restored unsaved changes from your last visit. They are being saved now.</span>
        <button onClick={() => setDismissedDraft(true)} className="ml-auto text-ide-muted hover:text-ide-text">
          Dismiss
        </button>
      </div>
    );
  }
  return null;
}
