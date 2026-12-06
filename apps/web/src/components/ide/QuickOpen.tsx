"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { basename, dirname } from "@/lib/paths";
import { useWorkspace } from "@/store/workspace";
import { FileIcon } from "../ui/FileIcon";

function score(path: string, query: string): number {
  if (!query) return 1;
  const p = path.toLowerCase();
  const q = query.toLowerCase();
  const name = basename(p);
  if (name.startsWith(q)) return 1000 - name.length;
  if (name.includes(q)) return 800 - name.length;
  if (p.includes(q)) return 600 - p.length;
  let i = 0;
  for (const ch of p) if (ch === q[i]) i += 1;
  return i === q.length ? 300 - p.length : -1;
}

export function QuickOpen() {
  const open = useWorkspace((s) => s.quickOpen);
  return open ? <QuickOpenPalette /> : null;
}

function QuickOpenPalette() {
  const files = useWorkspace((s) => s.files);
  const setQuickOpen = useWorkspace((s) => s.setQuickOpen);
  const openFile = useWorkspace((s) => s.openFile);
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  const results = useMemo(
    () =>
      Object.keys(files)
        .map((p) => ({ p, s: score(p, query) }))
        .filter((r) => r.s >= 0)
        .sort((a, b) => b.s - a.s || a.p.localeCompare(b.p))
        .slice(0, 50)
        .map((r) => r.p),
    [files, query],
  );

  useEffect(() => {
    requestAnimationFrame(() => inputRef.current?.focus());
  }, []);

  const choose = (path: string | undefined) => {
    if (path) openFile(path);
    setQuickOpen(false);
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-center bg-black/30 pt-[12vh]" onMouseDown={() => setQuickOpen(false)}>
      <div
        role="dialog"
        aria-label="Go to file"
        className="animate-fade-in h-fit w-[min(560px,92vw)] overflow-hidden rounded-lg border border-ide-line bg-ide-side shadow-2xl shadow-black/60"
        onMouseDown={(e) => e.stopPropagation()}
      >
        <input
          ref={inputRef}
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setIndex(0);
          }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") {
              e.preventDefault();
              setIndex((i) => Math.min(i + 1, results.length - 1));
            } else if (e.key === "ArrowUp") {
              e.preventDefault();
              setIndex((i) => Math.max(i - 1, 0));
            } else if (e.key === "Enter") {
              e.preventDefault();
              choose(results[index]);
            } else if (e.key === "Escape") {
              e.preventDefault();
              setQuickOpen(false);
            }
          }}
          placeholder="Search files by name"
          aria-label="Search files by name"
          className="h-10 w-full border-b border-ide-line bg-transparent px-3 text-[13px] outline-none placeholder:text-ide-dim"
        />
        <ul role="listbox" className="max-h-80 overflow-y-auto py-1">
          {results.length === 0 && <li className="px-3 py-2 text-[12.5px] text-ide-dim">No matching files</li>}
          {results.map((path, i) => (
            <li key={path} role="option" aria-selected={i === index}>
              <button
                type="button"
                onMouseEnter={() => setIndex(i)}
                onClick={() => choose(path)}
                className={`flex w-full items-center gap-2 px-3 py-1 text-left text-[13px] ${i === index ? "bg-ide-active" : ""}`}
              >
                <FileIcon name={basename(path)} />
                <span>{basename(path)}</span>
                <span className="truncate text-[11.5px] text-ide-dim">{dirname(path)}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
