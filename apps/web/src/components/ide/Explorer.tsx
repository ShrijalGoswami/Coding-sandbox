"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronRight, ChevronsDownUp, FilePlus, FolderPlus, Pencil, Trash } from "lucide-react";
import { buildTree, dirname, joinPath, type TreeNode } from "@/lib/paths";
import { isFileDirty, useWorkspace } from "@/store/workspace";
import { FileIcon, FolderIcon } from "../ui/FileIcon";
import { ConfirmDialog } from "../ui/Modal";
import { IconButton, SideBarHeader } from "./SideBar";

type Editing =
  | { mode: "new-file" | "new-folder"; parent: string }
  | { mode: "rename"; path: string; kind: "file" | "folder" };

interface MenuState {
  x: number;
  y: number;
  path: string;
  kind: "file" | "folder" | "root";
}

export function Explorer() {
  const files = useWorkspace((s) => s.files);
  const folders = useWorkspace((s) => s.folders);
  const task = useWorkspace((s) => s.task);
  const collapseAll = useWorkspace((s) => s.collapseAll);
  const [selected, setSelected] = useState<{ path: string; kind: "file" | "folder" } | null>(null);
  const [editing, setEditing] = useState<Editing | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [menu, setMenu] = useState<MenuState | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<{ path: string; kind: "file" | "folder" } | null>(null);

  const tree = useMemo(() => buildTree(Object.keys(files), folders), [files, folders]);

  const targetFolder = () => (selected ? (selected.kind === "folder" ? selected.path : dirname(selected.path)) : "");

  const startCreate = (mode: "new-file" | "new-folder", parent = targetFolder()) => {
    if (parent) useWorkspace.getState().toggleFolder(parent, true);
    setError(null);
    setEditing({ mode, parent });
  };

  const commit = (name: string) => {
    if (!editing) return;
    const ws = useWorkspace.getState();
    let err: string | null = null;
    if (editing.mode === "rename") {
      const target = joinPath(dirname(editing.path), name.trim());
      err = ws.rename(editing.path, target);
      if (!err) setSelected({ path: target, kind: editing.kind });
    } else {
      const path = joinPath(editing.parent, name.trim());
      err = editing.mode === "new-file" ? ws.createFile(path) : ws.createFolder(path);
      if (!err) setSelected({ path, kind: editing.mode === "new-file" ? "file" : "folder" });
    }
    if (err) setError(err);
    else {
      setEditing(null);
      setError(null);
    }
  };

  useEffect(() => {
    if (!menu) return;
    const close = () => setMenu(null);
    window.addEventListener("mousedown", close);
    window.addEventListener("blur", close);
    return () => {
      window.removeEventListener("mousedown", close);
      window.removeEventListener("blur", close);
    };
  }, [menu]);

  const onRowKey = (e: React.KeyboardEvent, node: TreeNode) => {
    if (e.key === "F2") {
      e.preventDefault();
      setEditing({ mode: "rename", path: node.path, kind: node.kind });
    } else if (e.key === "Delete") {
      e.preventDefault();
      setConfirmDelete({ path: node.path, kind: node.kind });
    }
  };

  return (
    <div className="flex h-full min-h-0 flex-col" onContextMenu={(e) => {
      e.preventDefault();
      setMenu({ x: e.clientX, y: e.clientY, path: "", kind: "root" });
    }}>
      <SideBarHeader title="Explorer">
        <IconButton label="New file" onClick={() => startCreate("new-file")}><FilePlus size={15} /></IconButton>
        <IconButton label="New folder" onClick={() => startCreate("new-folder")}><FolderPlus size={15} /></IconButton>
        <IconButton label="Collapse folders" onClick={collapseAll}><ChevronsDownUp size={15} /></IconButton>
      </SideBarHeader>
      <div className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wide text-ide-dim">{task?.id}</div>
      <div role="tree" aria-label="Workspace files" className="min-h-0 flex-1 overflow-y-auto pb-6">
        {editing && editing.mode !== "rename" && editing.parent === "" && (
          <InlineInput depth={0} kind={editing.mode === "new-file" ? "file" : "folder"} initial="" error={error}
            onCommit={commit} onCancel={() => { setEditing(null); setError(null); }} />
        )}
        {tree.map((node) => (
          <TreeRow
            key={node.path}
            node={node}
            depth={0}
            selected={selected?.path ?? null}
            editing={editing}
            error={error}
            onSelect={(n) => setSelected({ path: n.path, kind: n.kind })}
            onCommit={commit}
            onCancel={() => { setEditing(null); setError(null); }}
            onContext={(e, n) => {
              e.preventDefault();
              e.stopPropagation();
              setSelected({ path: n.path, kind: n.kind });
              setMenu({ x: e.clientX, y: e.clientY, path: n.path, kind: n.kind });
            }}
            onKey={onRowKey}
          />
        ))}
      </div>

      {menu && (
        <div
          role="menu"
          className="animate-fade-in fixed z-50 min-w-44 rounded-md border border-ide-line bg-ide-side py-1 text-[12.5px] shadow-xl shadow-black/50"
          style={{ left: Math.min(menu.x, window.innerWidth - 190), top: Math.min(menu.y, window.innerHeight - 160) }}
          onMouseDown={(e) => e.stopPropagation()}
        >
          <MenuItem icon={<FilePlus size={13} />} label="New file" onClick={() => {
            setMenu(null);
            startCreate("new-file", menu.kind === "folder" ? menu.path : menu.kind === "file" ? dirname(menu.path) : "");
          }} />
          <MenuItem icon={<FolderPlus size={13} />} label="New folder" onClick={() => {
            setMenu(null);
            startCreate("new-folder", menu.kind === "folder" ? menu.path : menu.kind === "file" ? dirname(menu.path) : "");
          }} />
          {menu.kind !== "root" && (
            <>
              <div className="my-1 h-px bg-ide-line" />
              <MenuItem icon={<Pencil size={13} />} label="Rename" hint="F2" onClick={() => {
                setMenu(null);
                setError(null);
                setEditing({ mode: "rename", path: menu.path, kind: menu.kind as "file" | "folder" });
              }} />
              <MenuItem icon={<Trash size={13} />} label="Delete" hint="Del" danger onClick={() => {
                setMenu(null);
                setConfirmDelete({ path: menu.path, kind: menu.kind as "file" | "folder" });
              }} />
            </>
          )}
        </div>
      )}

      <ConfirmDialog
        open={!!confirmDelete}
        title={`Delete ${confirmDelete?.kind ?? "file"}`}
        message={
          <p>
            Delete <code className="font-mono text-ide-text">{confirmDelete?.path}</code>
            {confirmDelete?.kind === "folder" ? " and everything inside it" : ""}? You can restore starter files
            with &ldquo;Reset workspace&rdquo; in the Task panel.
          </p>
        }
        confirmLabel="Delete"
        danger
        onCancel={() => setConfirmDelete(null)}
        onConfirm={() => {
          if (confirmDelete) useWorkspace.getState().remove(confirmDelete.path);
          setConfirmDelete(null);
          setSelected(null);
        }}
      />
    </div>
  );
}

function TreeRow({
  node, depth, selected, editing, error, onSelect, onCommit, onCancel, onContext, onKey,
}: {
  node: TreeNode;
  depth: number;
  selected: string | null;
  editing: Editing | null;
  error: string | null;
  onSelect: (n: TreeNode) => void;
  onCommit: (name: string) => void;
  onCancel: () => void;
  onContext: (e: React.MouseEvent, n: TreeNode) => void;
  onKey: (e: React.KeyboardEvent, n: TreeNode) => void;
}) {
  const expanded = useWorkspace((s) => !!s.expanded[node.path]);
  const active = useWorkspace((s) => s.activePath === node.path);
  const dirty = useWorkspace((s) => (node.kind === "file" ? isFileDirty(s.files[node.path]) : false));
  const isRenaming = editing?.mode === "rename" && editing.path === node.path;

  if (isRenaming) {
    return <InlineInput depth={depth} kind={node.kind} initial={node.name} error={error} onCommit={onCommit} onCancel={onCancel} />;
  }

  const onClick = () => {
    onSelect(node);
    if (node.kind === "folder") useWorkspace.getState().toggleFolder(node.path);
    else useWorkspace.getState().openFile(node.path);
  };

  return (
    <>
      <button
        type="button"
        role="treeitem"
        aria-expanded={node.kind === "folder" ? expanded : undefined}
        aria-selected={selected === node.path}
        onClick={onClick}
        onContextMenu={(e) => onContext(e, node)}
        onKeyDown={(e) => onKey(e, node)}
        title={node.path}
        className={`group flex h-[22px] w-full items-center gap-1.5 pr-2 text-left text-[13px] ${
          active ? "bg-ide-active text-ide-text" : selected === node.path ? "bg-ide-raised text-ide-text" : "text-[#c2c7cf] hover:bg-ide-raised/70"
        }`}
        style={{ paddingLeft: 8 + depth * 12 }}
      >
        {node.kind === "folder" ? (
          <>
            <ChevronRight size={13} className={`shrink-0 text-ide-muted transition-transform ${expanded ? "rotate-90" : ""}`} />
            <FolderIcon open={expanded} />
          </>
        ) : (
          <>
            <span className="w-[13px] shrink-0" />
            <FileIcon name={node.name} />
          </>
        )}
        <span className="truncate">{node.name}</span>
        {dirty && <span className="ml-auto size-1.5 shrink-0 rounded-full bg-ide-text/70" aria-label="unsaved changes" />}
      </button>
      {node.kind === "folder" && expanded && (
        <div role="group">
          {editing && editing.mode !== "rename" && editing.parent === node.path && (
            <InlineInput depth={depth + 1} kind={editing.mode === "new-file" ? "file" : "folder"} initial="" error={error}
              onCommit={onCommit} onCancel={onCancel} />
          )}
          {node.children.map((child) => (
            <TreeRow key={child.path} node={child} depth={depth + 1} selected={selected} editing={editing} error={error}
              onSelect={onSelect} onCommit={onCommit} onCancel={onCancel} onContext={onContext} onKey={onKey} />
          ))}
        </div>
      )}
    </>
  );
}

function InlineInput({
  depth, kind, initial, error, onCommit, onCancel,
}: {
  depth: number;
  kind: "file" | "folder";
  initial: string;
  error: string | null;
  onCommit: (name: string) => void;
  onCancel: () => void;
}) {
  const ref = useRef<HTMLInputElement>(null);
  const [value, setValue] = useState(initial);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.focus();
    const dot = initial.lastIndexOf(".");
    el.setSelectionRange(0, kind === "file" && dot > 0 ? dot : initial.length);
  }, [initial, kind]);

  return (
    <div style={{ paddingLeft: 8 + depth * 12 + 19 }} className="pr-2">
      <div className="flex h-[22px] items-center gap-1.5">
        {kind === "folder" ? <FolderIcon open={false} /> : <FileIcon name={value || "file"} />}
        <input
          ref={ref}
          value={value}
          aria-label={kind === "folder" ? "Folder name" : "File name"}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            e.stopPropagation();
            if (e.key === "Enter") {
              if (!value.trim()) onCancel();
              else onCommit(value);
            } else if (e.key === "Escape") onCancel();
          }}
          onBlur={() => {
            if (!value.trim() || value === initial) onCancel();
            else onCommit(value);
          }}
          className={`h-[20px] min-w-0 flex-1 border bg-ide-base px-1 font-sans text-[13px] outline-none ${error ? "border-ide-bad" : "border-ide-accent"}`}
        />
      </div>
      {error && <p className="mb-1 mt-0.5 rounded bg-ide-bad/15 px-1.5 py-0.5 text-[11.5px] text-[#ff9a9f]">{error}</p>}
    </div>
  );
}

function MenuItem({ icon, label, hint, danger, onClick }: { icon: React.ReactNode; label: string; hint?: string; danger?: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      role="menuitem"
      onClick={onClick}
      className={`flex w-full items-center gap-2 px-3 py-1 text-left hover:bg-ide-accent hover:text-white ${danger ? "text-[#ff9a9f]" : "text-ide-text"}`}
    >
      {icon}
      {label}
      {hint && <span className="ml-auto text-[11px] opacity-60">{hint}</span>}
    </button>
  );
}
