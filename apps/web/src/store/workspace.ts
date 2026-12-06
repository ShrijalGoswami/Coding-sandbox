"use client";

import { create } from "zustand";
import { api, ApiError } from "@/lib/api";
import { terminalBus } from "@/lib/events";
import { allFolders, basename, dirname, isInside, validatePath } from "@/lib/paths";
import { clearDraft, getSessionId, loadDraft, saveDraft } from "@/lib/session";
import type { RunMode, RunResult, SubmissionResult, TaskDetail, TaskSummary } from "@/lib/types";

export interface FileBuffer {
  content: string;
  /** Content as last saved on the server; null for files created since the last save. */
  saved: string | null;
}

export type SaveState = "saved" | "dirty" | "saving" | "error" | "conflict";
export type SidebarView = "explorer" | "search" | "task";
export type PanelTab = "terminal" | "output" | "tests";

interface Reveal {
  path: string;
  line: number;
  column: number;
  length: number;
}

interface UiPersisted {
  openTabs: string[];
  activePath: string | null;
  expanded: Record<string, boolean>;
}

export interface WorkspaceState {
  status: "idle" | "loading" | "ready" | "error";
  loadError: string | null;
  taskId: string | null;
  task: TaskDetail | null;
  tasks: TaskSummary[];

  files: Record<string, FileBuffer>;
  folders: string[];
  structureVersion: number;
  savedStructureVersion: number;
  revision: number;
  savedAt: string | null;
  saveState: SaveState;
  saveError: string | null;
  restoredDraft: boolean;
  modelEpoch: number;
  /** Incremented when the editor should take keyboard focus (e.g. after creating a file). */
  focusRequest: number;

  openTabs: string[];
  activePath: string | null;
  expanded: Record<string, boolean>;
  reveal: Reveal | null;
  cursor: { line: number; column: number };

  sidebarView: SidebarView;
  sidebarOpen: boolean;
  panelOpen: boolean;
  panelTab: PanelTab;
  quickOpen: boolean;
  submitOpen: boolean;

  busy: null | RunMode | "submit";
  lastRun: RunResult | null;
  lastTestRun: RunResult | null;
  lastSubmission: SubmissionResult | null;

  load: (taskId: string) => Promise<void>;
  openFile: (path: string, reveal?: Omit<Reveal, "path">) => void;
  closeTab: (path: string) => void;
  setActive: (path: string) => void;
  updateContent: (path: string, content: string) => void;
  createFile: (path: string) => string | null;
  createFolder: (path: string) => string | null;
  rename: (from: string, to: string) => string | null;
  remove: (path: string) => void;
  toggleFolder: (path: string, open?: boolean) => void;
  collapseAll: () => void;
  save: () => Promise<boolean>;
  resolveConflict: (choice: "reload" | "overwrite") => Promise<void>;
  runTask: (mode: RunMode, target?: string | null, source?: "ui" | "terminal") => Promise<void>;
  submit: () => Promise<SubmissionResult | null>;
  resetWorkspace: () => Promise<void>;
  refreshTasks: () => Promise<void>;
  setSidebar: (view: SidebarView) => void;
  toggleSidebar: () => void;
  setPanel: (tab: PanelTab) => void;
  togglePanel: () => void;
  setQuickOpen: (open: boolean) => void;
  setSubmitOpen: (open: boolean) => void;
  setCursor: (line: number, column: number) => void;
  clearReveal: () => void;
}

export function isDirty(s: Pick<WorkspaceState, "files" | "structureVersion" | "savedStructureVersion">): boolean {
  if (s.structureVersion !== s.savedStructureVersion) return true;
  return Object.values(s.files).some((f) => f.content !== f.saved);
}

export function isFileDirty(f: FileBuffer | undefined): boolean {
  return !!f && f.content !== f.saved;
}

const uiKey = (taskId: string) => `sde-sandbox:ui:${taskId}`;

function loadUi(taskId: string): UiPersisted | null {
  try {
    const raw = window.localStorage.getItem(uiKey(taskId));
    return raw ? (JSON.parse(raw) as UiPersisted) : null;
  } catch {
    return null;
  }
}

export function persistUi(s: WorkspaceState): void {
  if (!s.taskId || s.status !== "ready") return;
  try {
    const ui: UiPersisted = { openTabs: s.openTabs, activePath: s.activePath, expanded: s.expanded };
    window.localStorage.setItem(uiKey(s.taskId), JSON.stringify(ui));
  } catch {
    /* ignore */
  }
}

function errorMessage(err: unknown): string {
  return err instanceof ApiError ? err.message : "Unexpected error.";
}

// ---- save queue: one save in flight at a time; later calls chain behind it.
let saveChain: Promise<boolean> = Promise.resolve(true);
let autosaveTimer: ReturnType<typeof setTimeout> | null = null;
let draftTimer: ReturnType<typeof setTimeout> | null = null;
const AUTOSAVE_MS = 1200;

export const useWorkspace = create<WorkspaceState>((set, get) => {
  const scheduleAutosave = (delay = AUTOSAVE_MS) => {
    if (autosaveTimer) clearTimeout(autosaveTimer);
    autosaveTimer = setTimeout(() => void get().save(), delay);
  };

  const scheduleDraft = () => {
    if (draftTimer) clearTimeout(draftTimer);
    draftTimer = setTimeout(() => {
      const s = get();
      const sid = getSessionId();
      if (!sid || !s.taskId) return;
      if (!isDirty(s)) {
        clearDraft(sid, s.taskId);
        return;
      }
      const files: Record<string, string> = {};
      for (const [p, f] of Object.entries(s.files)) files[p] = f.content;
      saveDraft(sid, s.taskId, { baseRevision: s.revision, files, folders: s.folders, at: Date.now() });
    }, 400);
  };

  const markChanged = () => {
    set({ saveState: get().saveState === "conflict" ? "conflict" : "dirty" });
    scheduleDraft();
    if (get().saveState !== "conflict") scheduleAutosave();
  };

  const doSave = async (): Promise<boolean> => {
    const s = get();
    if (!s.taskId || s.status !== "ready") return true;
    if (!isDirty(s)) {
      if (s.saveState !== "conflict") set({ saveState: "saved" });
      return true;
    }
    if (s.saveState === "conflict") return false;
    const snapshot: Record<string, string> = {};
    for (const [p, f] of Object.entries(s.files)) snapshot[p] = f.content;
    const structure = s.structureVersion;
    const taskId = s.taskId;
    set({ saveState: "saving", saveError: null });
    try {
      const res = await api.saveWorkspace(taskId, s.revision, snapshot, s.folders);
      if (get().taskId !== taskId) return true;
      set((state) => {
        const files: Record<string, FileBuffer> = {};
        for (const [p, f] of Object.entries(state.files)) {
          // Only mark as saved what we actually sent; newer keystrokes stay dirty.
          files[p] = p in snapshot ? { ...f, saved: snapshot[p] } : f;
        }
        return { files, revision: res.revision, savedAt: res.saved_at, savedStructureVersion: structure };
      });
      const after = get();
      set({ saveState: isDirty(after) ? "dirty" : "saved" });
      scheduleDraft();
      if (isDirty(after)) scheduleAutosave();
      return true;
    } catch (err) {
      if (err instanceof ApiError && err.code === "workspace_revision_conflict") {
        set({ saveState: "conflict", saveError: err.message });
      } else {
        set({ saveState: "error", saveError: errorMessage(err) });
        scheduleAutosave(5000); // retry; the local draft keeps the work safe meanwhile
      }
      return false;
    }
  };

  const refreshTasks = async () => {
    try {
      const { items } = await api.listTasks();
      const current = get().taskId;
      set((state) => ({
        tasks: items,
        task: state.task && current ? { ...state.task, progress: items.find((t) => t.id === current)?.progress ?? null } : state.task,
      }));
    } catch {
      /* non-critical */
    }
  };

  return {
    status: "idle",
    loadError: null,
    taskId: null,
    task: null,
    tasks: [],
    files: {},
    folders: [],
    structureVersion: 0,
    savedStructureVersion: 0,
    revision: 0,
    savedAt: null,
    saveState: "saved",
    saveError: null,
    restoredDraft: false,
    modelEpoch: 0,
    focusRequest: 0,
    openTabs: [],
    activePath: null,
    expanded: {},
    reveal: null,
    cursor: { line: 1, column: 1 },
    sidebarView: "task",
    sidebarOpen: true,
    panelOpen: true,
    panelTab: "terminal",
    quickOpen: false,
    submitOpen: false,
    busy: null,
    lastRun: null,
    lastTestRun: null,
    lastSubmission: null,

    async load(taskId) {
      if (autosaveTimer) clearTimeout(autosaveTimer);
      set({ status: "loading", loadError: null, taskId, lastRun: null, lastTestRun: null, lastSubmission: null });
      try {
        const [task, ws, list, history] = await Promise.all([
          api.getTask(taskId),
          api.getWorkspace(taskId),
          api.listTasks(),
          api.listRuns(taskId).catch(() => ({ items: [] as RunResult[] })),
        ]);
        // Restore the latest results so panels are not empty after a refresh.
        const lastRun = history.items[0] ?? null;
        const lastTestRun = history.items.find((r) => r.mode === "test" && r.tests) ?? null;
        const files: Record<string, FileBuffer> = {};
        for (const f of ws.files) files[f.path] = { content: f.content, saved: f.content };
        let folders = ws.folders;
        let structureVersion = 0;
        let restoredDraft = false;

        const sid = getSessionId();
        const draft = sid ? loadDraft(sid, taskId) : null;
        if (draft && draft.baseRevision === ws.revision) {
          const sameFiles =
            Object.keys(draft.files).length === ws.files.length &&
            ws.files.every((f) => draft.files[f.path] === f.content);
          if (!sameFiles || draft.folders.join("|") !== ws.folders.join("|")) {
            for (const [p, content] of Object.entries(draft.files)) {
              files[p] = { content, saved: files[p]?.saved ?? null };
            }
            for (const p of Object.keys(files)) if (!(p in draft.files)) delete files[p];
            folders = draft.folders;
            structureVersion = 1;
            restoredDraft = true;
          }
        } else if (draft && sid) {
          clearDraft(sid, taskId); // server has newer work; the draft is stale
        }

        const ui = loadUi(taskId);
        const openTabs = (ui?.openTabs ?? task.open_files).filter((p) => p in files);
        const activePath = ui?.activePath && openTabs.includes(ui.activePath) ? ui.activePath : openTabs[0] ?? null;
        const expanded: Record<string, boolean> = ui?.expanded ?? {};
        if (!ui) {
          for (const p of openTabs) {
            let d = dirname(p);
            while (d) {
              expanded[d] = true;
              d = dirname(d);
            }
          }
        }

        set((state) => ({
          status: "ready",
          task,
          tasks: list.items,
          files,
          folders,
          structureVersion,
          savedStructureVersion: 0,
          revision: ws.revision,
          savedAt: ws.saved_at,
          saveState: restoredDraft ? "dirty" : "saved",
          saveError: null,
          restoredDraft,
          modelEpoch: state.modelEpoch + 1,
          openTabs,
          activePath,
          expanded,
          reveal: null,
          lastRun,
          lastTestRun,
        }));
        if (restoredDraft) scheduleAutosave(500);
      } catch (err) {
        set({ status: "error", loadError: errorMessage(err) });
        throw err;
      }
    },

    openFile(path, reveal) {
      const s = get();
      if (!(path in s.files)) return;
      const expanded = { ...s.expanded };
      let d = dirname(path);
      while (d) {
        expanded[d] = true;
        d = dirname(d);
      }
      set({
        openTabs: s.openTabs.includes(path) ? s.openTabs : [...s.openTabs, path],
        activePath: path,
        expanded,
        reveal: reveal ? { path, ...reveal } : null,
      });
    },

    closeTab(path) {
      const s = get();
      const idx = s.openTabs.indexOf(path);
      if (idx === -1) return;
      const openTabs = s.openTabs.filter((p) => p !== path);
      const activePath = s.activePath === path ? openTabs[Math.min(idx, openTabs.length - 1)] ?? null : s.activePath;
      set({ openTabs, activePath });
    },

    setActive(path) {
      set({ activePath: path });
    },

    updateContent(path, content) {
      const f = get().files[path];
      if (!f || f.content === content) return;
      set((state) => ({ files: { ...state.files, [path]: { ...f, content } } }));
      markChanged();
    },

    createFile(path) {
      const s = get();
      const err = validatePath(path);
      if (err) return err;
      if (path in s.files || allFolders(Object.keys(s.files), s.folders).has(path)) return "A file or folder with that name already exists.";
      for (let d = dirname(path); d; d = dirname(d)) if (d in s.files) return `'${d}' is a file.`;
      set((state) => ({
        files: { ...state.files, [path]: { content: "", saved: null } },
        structureVersion: state.structureVersion + 1,
        focusRequest: state.focusRequest + 1,
      }));
      get().openFile(path);
      markChanged();
      return null;
    },

    createFolder(path) {
      const s = get();
      const err = validatePath(path);
      if (err) return err;
      if (path in s.files || allFolders(Object.keys(s.files), s.folders).has(path)) return "A file or folder with that name already exists.";
      for (let d = dirname(path); d; d = dirname(d)) if (d in s.files) return `'${d}' is a file.`;
      set((state) => ({
        folders: [...state.folders, path].sort(),
        structureVersion: state.structureVersion + 1,
        expanded: { ...state.expanded, [path]: true, ...(dirname(path) ? { [dirname(path)]: true } : {}) },
      }));
      markChanged();
      return null;
    },

    rename(from, to) {
      if (from === to) return null;
      const s = get();
      const err = validatePath(to);
      if (err) return err;
      const folderSet = allFolders(Object.keys(s.files), s.folders);
      if (to in s.files || folderSet.has(to)) return "A file or folder with that name already exists.";
      const isFolder = !(from in s.files);
      if (isFolder && isInside(to, from)) return "Cannot move a folder into itself.";
      const move = (p: string) => (isInside(p, from) ? to + p.slice(from.length) : p);

      const files: Record<string, FileBuffer> = {};
      for (const [p, f] of Object.entries(s.files)) files[move(p)] = f;
      const folders = s.folders.map(move);
      const expanded: Record<string, boolean> = {};
      for (const [p, v] of Object.entries(s.expanded)) expanded[move(p)] = v;
      set({
        files,
        folders,
        expanded,
        openTabs: s.openTabs.map(move),
        activePath: s.activePath ? move(s.activePath) : null,
        structureVersion: s.structureVersion + 1,
      });
      markChanged();
      return null;
    },

    remove(path) {
      const s = get();
      const files: Record<string, FileBuffer> = {};
      for (const [p, f] of Object.entries(s.files)) if (!isInside(p, path)) files[p] = f;
      const openTabs = s.openTabs.filter((p) => !isInside(p, path));
      set({
        files,
        folders: s.folders.filter((f) => !isInside(f, path)),
        openTabs,
        activePath: s.activePath && isInside(s.activePath, path) ? openTabs[openTabs.length - 1] ?? null : s.activePath,
        structureVersion: s.structureVersion + 1,
      });
      markChanged();
    },

    toggleFolder(path, open) {
      set((state) => ({ expanded: { ...state.expanded, [path]: open ?? !state.expanded[path] } }));
    },

    collapseAll() {
      set({ expanded: {} });
    },

    save() {
      if (autosaveTimer) {
        clearTimeout(autosaveTimer);
        autosaveTimer = null;
      }
      saveChain = saveChain.then(doSave, doSave);
      return saveChain;
    },

    async resolveConflict(choice) {
      const s = get();
      if (!s.taskId) return;
      const ws = await api.getWorkspace(s.taskId);
      if (choice === "reload") {
        const files: Record<string, FileBuffer> = {};
        for (const f of ws.files) files[f.path] = { content: f.content, saved: f.content };
        const sid = getSessionId();
        if (sid) clearDraft(sid, s.taskId);
        set((state) => ({
          files,
          folders: ws.folders,
          revision: ws.revision,
          savedAt: ws.saved_at,
          structureVersion: 0,
          savedStructureVersion: 0,
          saveState: "saved",
          saveError: null,
          modelEpoch: state.modelEpoch + 1,
          openTabs: state.openTabs.filter((p) => p in files),
          activePath: state.activePath && state.activePath in files ? state.activePath : null,
        }));
      } else {
        // Keep local buffers, adopt the server revision, then save over it.
        set((state) => ({ revision: ws.revision, saveState: "dirty", saveError: null, structureVersion: state.structureVersion + 1 }));
        await get().save();
      }
    },

    async runTask(mode, target = null, source = "ui") {
      const s = get();
      if (s.busy || !s.taskId || !s.task) return;
      const label = mode === "run" ? s.task.run_label : target ? `pytest ${target}` : s.task.test_label;
      set({ busy: mode, panelOpen: true, panelTab: source === "terminal" ? "terminal" : mode === "test" ? "tests" : "terminal" });
      terminalBus.emit({ type: "exec-start", label });
      try {
        const saved = await get().save();
        if (!saved) {
          const msg = get().saveState === "conflict"
            ? "Workspace changed in another tab. Resolve the conflict first."
            : `Could not save before running: ${get().saveError ?? "unknown error"}`;
          terminalBus.emit({ type: "exec-error", label, message: msg });
          return;
        }
        const run = await api.createRun(s.taskId, mode, get().revision, target);
        set(mode === "test" ? { lastRun: run, lastTestRun: run } : { lastRun: run });
        terminalBus.emit({ type: "exec-result", label, run });
        if (mode === "test") void refreshTasks();
      } catch (err) {
        if (err instanceof ApiError && err.code === "workspace_revision_conflict") set({ saveState: "conflict" });
        terminalBus.emit({ type: "exec-error", label, message: errorMessage(err) });
      } finally {
        set({ busy: null });
      }
    },

    async submit() {
      const s = get();
      if (s.busy || !s.taskId) return null;
      set({ busy: "submit" });
      try {
        const saved = await get().save();
        if (!saved) throw new ApiError(409, "save_failed", get().saveError ?? "Save your changes before submitting.");
        const result = await api.submit(s.taskId, get().revision);
        set({ lastSubmission: result });
        terminalBus.emit({ type: "info", message: `Submitted revision ${result.workspace_revision} at ${new Date(result.submitted_at).toLocaleTimeString()}` });
        void refreshTasks();
        return result;
      } finally {
        set({ busy: null });
      }
    },

    async resetWorkspace() {
      const s = get();
      if (!s.taskId) return;
      const ws = await api.resetWorkspace(s.taskId);
      const files: Record<string, FileBuffer> = {};
      for (const f of ws.files) files[f.path] = { content: f.content, saved: f.content };
      const sid = getSessionId();
      if (sid) clearDraft(sid, s.taskId);
      const openTabs = (s.task?.open_files ?? []).filter((p) => p in files);
      set((state) => ({
        files,
        folders: ws.folders,
        revision: ws.revision,
        savedAt: ws.saved_at,
        structureVersion: 0,
        savedStructureVersion: 0,
        saveState: "saved",
        modelEpoch: state.modelEpoch + 1,
        openTabs,
        activePath: openTabs[0] ?? null,
      }));
      terminalBus.emit({ type: "info", message: "Workspace reset to the starter files." });
    },

    refreshTasks,

    setSidebar(view) {
      const s = get();
      if (s.sidebarOpen && s.sidebarView === view) set({ sidebarOpen: false });
      else set({ sidebarView: view, sidebarOpen: true });
    },
    toggleSidebar() {
      set((state) => ({ sidebarOpen: !state.sidebarOpen }));
    },
    setPanel(tab) {
      set({ panelTab: tab, panelOpen: true });
    },
    togglePanel() {
      set((state) => ({ panelOpen: !state.panelOpen }));
    },
    setQuickOpen(open) {
      set({ quickOpen: open });
    },
    setSubmitOpen(open) {
      set({ submitOpen: open });
    },
    setCursor(line, column) {
      set({ cursor: { line, column } });
    },
    clearReveal() {
      set({ reveal: null });
    },
  };
});

export const fileName = basename;
