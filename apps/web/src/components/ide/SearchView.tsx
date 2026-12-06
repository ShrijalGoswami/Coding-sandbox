"use client";

import { useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import { CaseSensitive, ChevronRight } from "lucide-react";
import { basename, dirname } from "@/lib/paths";
import { useWorkspace } from "@/store/workspace";
import { FileIcon } from "../ui/FileIcon";
import { SideBarHeader } from "./SideBar";

interface Match {
  line: number;
  column: number;
  length: number;
  text: string;
}

const MAX_MATCHES = 500;

export function SearchView() {
  const files = useWorkspace((s) => s.files);
  const openFile = useWorkspace((s) => s.openFile);
  const [query, setQuery] = useState("");
  const [caseSensitive, setCaseSensitive] = useState(false);
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});
  const deferred = useDeferredValue(query);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => inputRef.current?.focus(), []);

  const results = useMemo(() => {
    const out: { path: string; matches: Match[] }[] = [];
    if (!deferred) return { out, total: 0, capped: false };
    const needle = caseSensitive ? deferred : deferred.toLowerCase();
    let total = 0;
    for (const path of Object.keys(files).sort()) {
      const lines = files[path].content.split("\n");
      const matches: Match[] = [];
      lines.forEach((text, i) => {
        if (total >= MAX_MATCHES) return;
        const hay = caseSensitive ? text : text.toLowerCase();
        let from = 0;
        let idx = hay.indexOf(needle, from);
        while (idx !== -1 && total < MAX_MATCHES) {
          matches.push({ line: i + 1, column: idx + 1, length: deferred.length, text });
          total += 1;
          from = idx + Math.max(needle.length, 1);
          idx = hay.indexOf(needle, from);
        }
      });
      if (matches.length) out.push({ path, matches });
    }
    return { out, total, capped: total >= MAX_MATCHES };
  }, [files, deferred, caseSensitive]);

  return (
    <div className="flex h-full min-h-0 flex-col">
      <SideBarHeader title="Search" />
      <div className="px-3 pb-2">
        <div className="flex items-center rounded border border-ide-line bg-ide-base focus-within:border-ide-accent">
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search in workspace"
            aria-label="Search in workspace"
            className="h-7 min-w-0 flex-1 bg-transparent px-2 text-[13px] outline-none placeholder:text-ide-dim"
          />
          <button
            type="button"
            title="Match case"
            aria-pressed={caseSensitive}
            onClick={() => setCaseSensitive((v) => !v)}
            className={`mr-1 rounded p-0.5 ${caseSensitive ? "bg-ide-accent-soft text-ide-accent" : "text-ide-dim hover:text-ide-muted"}`}
          >
            <CaseSensitive size={16} />
          </button>
        </div>
        {deferred && (
          <p className="mt-2 text-[11.5px] text-ide-dim">
            {results.total === 0 ? "No results." : `${results.total}${results.capped ? "+" : ""} results in ${results.out.length} files`}
          </p>
        )}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto pb-4">
        {results.out.map(({ path, matches }) => (
          <div key={path}>
            <button
              type="button"
              onClick={() => setCollapsed((c) => ({ ...c, [path]: !c[path] }))}
              className="flex h-[22px] w-full items-center gap-1.5 px-2 text-left text-[13px] hover:bg-ide-raised/70"
            >
              <ChevronRight size={13} className={`shrink-0 text-ide-muted transition-transform ${collapsed[path] ? "" : "rotate-90"}`} />
              <FileIcon name={basename(path)} />
              <span className="truncate">{basename(path)}</span>
              <span className="truncate text-[11.5px] text-ide-dim">{dirname(path)}</span>
              <span className="ml-auto rounded-full bg-ide-raised px-1.5 text-[10.5px] text-ide-muted">{matches.length}</span>
            </button>
            {!collapsed[path] &&
              matches.map((m, i) => {
                const start = Math.max(0, m.column - 1 - 24);
                const before = (start > 0 ? "…" : "") + m.text.slice(start, m.column - 1).trimStart();
                const hit = m.text.slice(m.column - 1, m.column - 1 + m.length);
                const after = m.text.slice(m.column - 1 + m.length, m.column - 1 + m.length + 80);
                return (
                  <button
                    key={i}
                    type="button"
                    onClick={() => openFile(path, { line: m.line, column: m.column, length: m.length })}
                    className="flex h-[22px] w-full items-center gap-2 pl-9 pr-2 text-left font-mono text-[12px] text-ide-muted hover:bg-ide-raised/70"
                    title={`${path}:${m.line}`}
                  >
                    <span className="truncate">
                      {before}
                      <mark className="rounded-sm bg-[#5a4a1c] text-[#f5e2a8]">{hit}</mark>
                      {after}
                    </span>
                    <span className="ml-auto shrink-0 text-[10.5px] text-ide-dim">{m.line}</span>
                  </button>
                );
              })}
          </div>
        ))}
      </div>
    </div>
  );
}
