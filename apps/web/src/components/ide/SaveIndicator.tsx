"use client";

import { Check, CircleDot, CloudOff, LoaderCircle } from "lucide-react";
import { useWorkspace } from "@/store/workspace";

export function SaveIndicator() {
  const saveState = useWorkspace((s) => s.saveState);
  const saveError = useWorkspace((s) => s.saveError);
  const map = {
    saved: { icon: <Check size={12} />, text: "Saved", cls: "text-ide-dim" },
    dirty: { icon: <CircleDot size={12} />, text: "Unsaved", cls: "text-ide-muted" },
    saving: { icon: <LoaderCircle size={12} className="animate-spin" />, text: "Saving…", cls: "text-ide-muted" },
    error: { icon: <CloudOff size={12} />, text: "Offline · kept locally", cls: "text-ide-warn" },
    conflict: { icon: <CloudOff size={12} />, text: "Conflict", cls: "text-ide-bad" },
  }[saveState];
  return (
    <span className={`mr-1 hidden items-center gap-1.5 text-[11.5px] md:inline-flex ${map.cls}`} title={saveError ?? map.text} role="status">
      {map.icon}
      {map.text}
    </span>
  );
}
