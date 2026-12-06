"use client";

import { useEffect, useRef, useState } from "react";
import Editor, { type BeforeMount, type OnMount } from "@monaco-editor/react";
import type * as MonacoNs from "monaco-editor";
import { ChevronRight, Info, LoaderCircle, X } from "lucide-react";
import { basename, languageFor } from "@/lib/paths";
import { isFileDirty, useWorkspace } from "@/store/workspace";
import { FileIcon } from "../ui/FileIcon";

type Monaco = typeof MonacoNs;

const THEME = "sandbox-dark";

const defineTheme: BeforeMount = (monaco) => {
  monaco.editor.defineTheme(THEME, {
    base: "vs-dark",
    inherit: true,
    rules: [
      { token: "comment", foreground: "6b7385", fontStyle: "italic" },
      { token: "keyword", foreground: "c597f0" },
      { token: "string", foreground: "9fd4a3" },
      { token: "number", foreground: "f0b47a" },
      { token: "type", foreground: "6fc3df" },
    ],
    colors: {
      "editor.background": "#181b21",
      "editor.foreground": "#d5d9e0",
      "editor.lineHighlightBackground": "#1e222a",
      "editor.lineHighlightBorder": "#00000000",
      "editorLineNumber.foreground": "#474e5b",
      "editorLineNumber.activeForeground": "#a9b0bc",
      "editorCursor.foreground": "#4c8dff",
      "editor.selectionBackground": "#2c4a7c",
      "editor.inactiveSelectionBackground": "#2a3342",
      "editorIndentGuide.background1": "#252a32",
      "editorIndentGuide.activeBackground1": "#3a404c",
      "editorWidget.background": "#14171c",
      "editorWidget.border": "#2a2f38",
      "editorSuggestWidget.background": "#14171c",
      "editorSuggestWidget.selectedBackground": "#262b35",
      "input.background": "#0e1014",
      "input.border": "#2a2f38",
      "focusBorder": "#4c8dff",
      "scrollbarSlider.background": "#2e333d80",
      "scrollbarSlider.hoverBackground": "#3a404ca0",
      "minimap.background": "#181b21",
      "editorGutter.background": "#181b21",
      "editorStickyScroll.background": "#181b21",
      "editorStickyScrollHover.background": "#1e222a",
    },
  });
};

function monoFontFamily(): string {
  if (typeof window === "undefined") return "monospace";
  const v = getComputedStyle(document.documentElement).getPropertyValue("--font-jetbrains").trim();
  return `${v ? v + ", " : ""}"Cascadia Code", Consolas, monospace`;
}

export function EditorArea() {
  const taskId = useWorkspace((s) => s.taskId);
  const task = useWorkspace((s) => s.task);
  const openTabs = useWorkspace((s) => s.openTabs);
  const activePath = useWorkspace((s) => s.activePath);
  const modelEpoch = useWorkspace((s) => s.modelEpoch);
  const content = useWorkspace((s) => (s.activePath ? s.files[s.activePath]?.content : undefined));
  const fileKeys = useWorkspace((s) => Object.keys(s.files).join("\n"));
  const reveal = useWorkspace((s) => s.reveal);
  const focusRequest = useWorkspace((s) => s.focusRequest);
  const editorRef = useRef<MonacoNs.editor.IStandaloneCodeEditor | null>(null);
  const monacoRef = useRef<Monaco | null>(null);
  const [ready, setReady] = useState(false);

  const uriFor = (path: string) => `file:///${taskId}/${path}`;

  // Dispose models of files that were deleted or renamed.
  useEffect(() => {
    const monaco = monacoRef.current;
    if (!monaco || !taskId) return;
    const alive = new Set(fileKeys.split("\n").map((p) => monaco.Uri.parse(`file:///${taskId}/${p}`).toString()));
    for (const model of monaco.editor.getModels()) {
      const uri = model.uri.toString();
      if (uri.startsWith(`file:///${taskId}/`) && !alive.has(uri) && model !== editorRef.current?.getModel()) {
        model.dispose();
      }
    }
  }, [fileKeys, taskId]);

  // Fresh models after load / reset / conflict reload (contents replaced wholesale).
  useEffect(() => {
    return () => {
      monacoRef.current?.editor.getModels().forEach((m) => m.dispose());
    };
  }, [modelEpoch, taskId]);

  // Focus the editor when asked (new file created).
  const handledFocus = useRef(0);
  useEffect(() => {
    if (!ready || focusRequest === handledFocus.current) return;
    handledFocus.current = focusRequest;
    requestAnimationFrame(() => editorRef.current?.focus());
  }, [focusRequest, ready, activePath]);

  // Reveal a search hit.
  useEffect(() => {
    const editor = editorRef.current;
    const monaco = monacoRef.current;
    if (!ready || !reveal || !editor || !monaco || reveal.path !== activePath) return;
    const { line, column, length } = reveal;
    requestAnimationFrame(() => {
      editor.revealLineInCenter(line);
      editor.setSelection(new monaco.Selection(line, column, line, column + length));
      editor.focus();
      useWorkspace.getState().clearReveal();
    });
  }, [reveal, activePath, ready]);

  const onMount: OnMount = (editor, monaco) => {
    editorRef.current = editor;
    monacoRef.current = monaco;
    setReady(true);
    editor.onDidChangeCursorPosition((e) => useWorkspace.getState().setCursor(e.position.lineNumber, e.position.column));
    if (typeof document !== "undefined" && document.fonts) {
      void document.fonts.ready.then(() => monaco.editor.remeasureFonts());
    }
    editor.focus();
  };

  const isProtected = !!activePath && !!task?.protected_paths.some((p) => activePath === p || activePath.startsWith(`${p}/`));

  return (
    <div className="flex min-h-0 flex-1 flex-col bg-ide-editor">
      <Tabs tabs={openTabs} active={activePath} />
      {activePath && content !== undefined ? (
        <>
          <Breadcrumbs path={activePath} />
          {isProtected && (
            <div className="flex items-center gap-2 border-b border-ide-line bg-ide-side/60 px-3 py-1 text-[11.5px] text-ide-muted">
              <Info size={12} className="shrink-0 text-ide-accent" />
              You can edit this file while you work, but the original version is used when your submission is graded.
            </div>
          )}
          <div className="min-h-0 flex-1">
            <Editor
              key={`${taskId}:${modelEpoch}`}
              theme={THEME}
              beforeMount={defineTheme}
              onMount={onMount}
              path={uriFor(activePath)}
              language={languageFor(activePath)}
              value={content}
              onChange={(value) => useWorkspace.getState().updateContent(activePath, value ?? "")}
              loading={
                <div className="flex items-center gap-2 text-[12px] text-ide-muted">
                  <LoaderCircle size={14} className="animate-spin" /> Loading editor…
                </div>
              }
              options={{
                fontFamily: monoFontFamily(),
                fontSize: 13,
                lineHeight: 20,
                fontLigatures: true,
                minimap: { enabled: true, renderCharacters: false, maxColumn: 80, scale: 1 },
                scrollBeyondLastLine: false,
                smoothScrolling: true,
                cursorBlinking: "smooth",
                cursorSmoothCaretAnimation: "on",
                padding: { top: 10, bottom: 10 },
                renderLineHighlight: "all",
                bracketPairColorization: { enabled: true },
                guides: { bracketPairs: "active", indentation: true },
                stickyScroll: { enabled: true },
                tabSize: 4,
                insertSpaces: true,
                wordWrap: activePath.endsWith(".md") ? "on" : "off",
                automaticLayout: true,
                fixedOverflowWidgets: true,
                scrollbar: { verticalScrollbarSize: 10, horizontalScrollbarSize: 10 },
              }}
            />
          </div>
        </>
      ) : (
        <EmptyEditor />
      )}
    </div>
  );
}

function Tabs({ tabs, active }: { tabs: string[]; active: string | null }) {
  const scroller = useRef<HTMLDivElement>(null);
  useEffect(() => {
    scroller.current?.querySelector<HTMLElement>("[data-active='true']")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [active]);
  if (tabs.length === 0) return <div className="h-9 shrink-0 border-b border-ide-line bg-ide-side" />;
  return (
    <div ref={scroller} role="tablist" aria-label="Open files" className="flex h-9 shrink-0 overflow-x-auto border-b border-ide-line bg-ide-side [scrollbar-width:none]">
      {tabs.map((path) => (
        <Tab key={path} path={path} active={path === active} />
      ))}
    </div>
  );
}

function Tab({ path, active }: { path: string; active: boolean }) {
  const dirty = useWorkspace((s) => isFileDirty(s.files[path]));
  const setActive = useWorkspace((s) => s.setActive);
  const closeTab = useWorkspace((s) => s.closeTab);
  return (
    <div
      role="tab"
      aria-selected={active}
      data-active={active}
      title={path}
      tabIndex={0}
      onClick={() => setActive(path)}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") setActive(path);
      }}
      onAuxClick={(e) => {
        if (e.button === 1) closeTab(path);
      }}
      className={`group relative flex h-full max-w-56 shrink-0 cursor-pointer items-center gap-1.5 border-r border-ide-line pl-3 pr-1.5 text-[12.5px] transition-colors ${
        active ? "bg-ide-editor text-ide-text" : "text-ide-muted hover:bg-ide-raised/50 hover:text-ide-text"
      }`}
    >
      {active && <span className="absolute inset-x-0 top-0 h-px bg-ide-accent" />}
      <FileIcon name={basename(path)} size={13} />
      <span className="truncate">{basename(path)}</span>
      <button
        type="button"
        aria-label={`Close ${basename(path)}`}
        onClick={(e) => {
          e.stopPropagation();
          closeTab(path);
        }}
        className="relative ml-0.5 flex size-5 shrink-0 items-center justify-center rounded hover:bg-ide-active"
      >
        {dirty ? (
          <>
            <span className="size-2 rounded-full bg-ide-text/80 group-hover:hidden" />
            <X size={13} className="hidden group-hover:block" />
          </>
        ) : (
          <X size={13} className={active ? "opacity-80" : "opacity-0 group-hover:opacity-80"} />
        )}
      </button>
    </div>
  );
}

function Breadcrumbs({ path }: { path: string }) {
  const parts = path.split("/");
  return (
    <div className="flex h-6 shrink-0 items-center gap-0.5 px-3 text-[12px] text-ide-dim">
      {parts.map((part, i) => (
        <span key={i} className="inline-flex items-center gap-0.5">
          {i > 0 && <ChevronRight size={12} />}
          <span className={i === parts.length - 1 ? "text-ide-muted" : ""}>{part}</span>
        </span>
      ))}
    </div>
  );
}

function EmptyEditor() {
  const shortcuts: [string, string][] = [
    ["Go to file", "Ctrl P"],
    ["Run", "Ctrl Enter"],
    ["Run tests", "Ctrl Shift Enter"],
    ["Search workspace", "Ctrl Shift F"],
    ["Toggle panel", "Ctrl J"],
  ];
  return (
    <div className="flex flex-1 items-center justify-center">
      <dl className="grid grid-cols-[auto_auto] gap-x-6 gap-y-2 text-[12.5px]">
        {shortcuts.map(([label, keys]) => (
          <div key={label} className="contents">
            <dt className="text-right text-ide-dim">{label}</dt>
            <dd className="font-mono text-[11.5px] text-ide-muted">{keys}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
