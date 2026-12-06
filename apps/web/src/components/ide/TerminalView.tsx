"use client";

import { useEffect, useRef } from "react";
import "@xterm/xterm/css/xterm.css";
import type { Terminal as XTerm } from "@xterm/xterm";
import type { FitAddon as XFitAddon } from "@xterm/addon-fit";
import { terminalBus, type TerminalEvent } from "@/lib/events";
import { allFolders, basename } from "@/lib/paths";
import { parseCommand } from "@/lib/terminal-commands";
import type { RunResult } from "@/lib/types";
import { useWorkspace } from "@/store/workspace";

const C = {
  reset: "\x1b[0m",
  dim: "\x1b[90m",
  red: "\x1b[31m",
  green: "\x1b[32m",
  yellow: "\x1b[33m",
  blue: "\x1b[34m",
  cyan: "\x1b[36m",
  bold: "\x1b[1m",
};

const HELP = [
  `${C.bold}Sandbox terminal${C.reset} ${C.dim}(commands run in an isolated container, not a shell)${C.reset}`,
  "",
  `  ${C.cyan}run${C.reset} | <run command>        run the task's program`,
  `  ${C.cyan}test${C.reset} | pytest [file]       run all tests, or one test file`,
  `  ${C.cyan}ls${C.reset} [dir]   ${C.cyan}cat${C.reset} <file>   ${C.cyan}pwd${C.reset}   list / print workspace files`,
  `  ${C.cyan}save${C.reset}   ${C.cyan}submit${C.reset}   ${C.cyan}history${C.reset}   ${C.cyan}clear${C.reset}`,
  "",
  `${C.dim}Shortcuts: Ctrl+Enter run · Ctrl+Shift+Enter test · Ctrl+L clear · Tab completes paths${C.reset}`,
];

function prompt(taskId: string): string {
  return `${C.green}candidate@sandbox${C.reset}:${C.blue}~/${taskId}${C.reset}$ `;
}

function describeResult(run: RunResult): string[] {
  const lines: string[] = [];
  const meta = `${C.dim}(${run.duration_ms ?? 0} ms · rev ${run.workspace_revision})${C.reset}`;
  if (run.stdout_truncated || run.stderr_truncated) lines.push(`${C.yellow}… output truncated at the sandbox limit${C.reset}`);
  if (run.tests) {
    const t = run.tests;
    const parts = [`${C.green}${t.passed} passed${C.reset}`];
    if (t.failed) parts.push(`${C.red}${t.failed} failed${C.reset}`);
    if (t.errors) parts.push(`${C.red}${t.errors} errors${C.reset}`);
    if (t.skipped) parts.push(`${C.yellow}${t.skipped} skipped${C.reset}`);
    lines.push(`Tests: ${parts.join(", ")} ${C.dim}(${t.total} total)${C.reset}`);
  }
  if (run.status === "timed_out") {
    lines.push(`${C.yellow}⏱  Timed out: the process and its children were stopped.${C.reset} ${meta}`);
  } else if (run.status === "failed") {
    lines.push(`${C.red}✘ The sandbox could not run this job.${C.reset} ${meta}`);
  } else if (run.exit_code === 0) {
    lines.push(`${C.green}✔ Exited with code 0${C.reset} ${meta}`);
  } else {
    lines.push(`${C.red}✘ Exited with code ${run.exit_code}${C.reset} ${meta}`);
  }
  const limits = run.limits_hit.filter((l) => l !== "timeout");
  if (limits.length) lines.push(`${C.yellow}⚠  Resource limit reached: ${limits.join(", ")}${C.reset}`);
  return lines;
}

export function TerminalView({ visible }: { visible: boolean }) {
  const hostRef = useRef<HTMLDivElement>(null);
  const termRef = useRef<XTerm | null>(null);
  const fitRef = useRef<XFitAddon | null>(null);
  const taskId = useWorkspace((s) => s.taskId) ?? "workspace";

  useEffect(() => {
    let disposed = false;
    let cleanup: (() => void) | undefined;

    void (async () => {
      const [{ Terminal }, { FitAddon }] = await Promise.all([import("@xterm/xterm"), import("@xterm/addon-fit")]);
      if (disposed || !hostRef.current) return;
      const mono = getComputedStyle(document.documentElement).getPropertyValue("--font-jetbrains").trim();
      const term = new Terminal({
        fontFamily: `${mono ? mono + ", " : ""}Consolas, monospace`,
        fontSize: 12.5,
        lineHeight: 1.25,
        cursorBlink: true,
        convertEol: true,
        scrollback: 5000,
        theme: {
          background: "#14171c",
          foreground: "#d5d9e0",
          cursor: "#4c8dff",
          selectionBackground: "#2c4a7c",
          black: "#1e222a",
          brightBlack: "#5f6672",
          red: "#f2545b",
          green: "#3fb950",
          yellow: "#d6a243",
          blue: "#4c8dff",
          magenta: "#c597f0",
          cyan: "#56b6c2",
          white: "#d5d9e0",
        },
      });
      const fit = new FitAddon();
      term.loadAddon(fit);
      term.open(hostRef.current);
      termRef.current = term;
      fitRef.current = fit;
      requestAnimationFrame(() => fit.fit());

      let line = "";
      let history: string[] = [];
      let historyIndex = -1;
      let running = false;
      const currentTask = () => useWorkspace.getState().taskId ?? "workspace";
      const writePrompt = () => term.write(`\r\n${prompt(currentTask())}`);
      const writeLines = (lines: string[]) => lines.forEach((l) => term.writeln(l));

      term.writeln(`${C.dim}Isolated sandbox · Python 3.11 · no network · type ${C.reset}${C.cyan}help${C.reset}${C.dim} for commands${C.reset}`);
      term.write(prompt(currentTask()));

      const writeOutput = (text: string, color?: string) => {
        if (!text) return;
        const body = text.endsWith("\n") ? text : text + "\n";
        if (color && !text.includes("\x1b[")) term.write(color + body + C.reset);
        else term.write(body);
      };

      const onEvent = (event: TerminalEvent) => {
        if (event.type === "info" && event.message === "\u0000clear") {
          term.clear();
          return;
        }
        if (event.type === "exec-start") {
          if (!running) {
            // Triggered by a toolbar button or shortcut: echo it as if typed.
            term.write(`\r\x1b[2K${prompt(currentTask())}${event.label}\r\n`);
            line = "";
          }
          running = true;
          term.writeln(`${C.dim}Saving and starting sandbox job…${C.reset}`);
        } else if (event.type === "exec-result") {
          term.write("\x1b[1A\x1b[2K"); // replace the "starting" line
          writeOutput(event.run.stdout);
          writeOutput(event.run.stderr, C.red);
          writeLines(describeResult(event.run));
          running = false;
          writePrompt();
        } else if (event.type === "exec-error") {
          term.writeln(`${C.red}✘ ${event.message}${C.reset}`);
          running = false;
          writePrompt();
        } else if (event.type === "info") {
          term.write(`\r\x1b[2K${C.cyan}ℹ ${event.message}${C.reset}`);
          writePrompt();
          term.write(line);
        }
      };
      const unsubscribe = terminalBus.subscribe(onEvent);

      const execute = (input: string) => {
        const ws = useWorkspace.getState();
        const task = ws.task;
        if (input.trim()) {
          history = [...history.filter((h) => h !== input), input].slice(-100);
        }
        historyIndex = -1;
        const action = parseCommand(input, {
          runLabel: task?.run_label ?? "python main.py",
          testTargetGlob: task?.test_target_glob ?? "tests/test_*.py",
          fileExists: (p) => p in ws.files,
        });
        switch (action.kind) {
          case "noop":
            break;
          case "help":
            writeLines(HELP);
            break;
          case "clear":
            term.clear();
            term.write(`\r\x1b[2K${prompt(currentTask())}`);
            return;
          case "pwd":
            term.writeln(`/workspace/${currentTask()}`);
            break;
          case "history":
            history.forEach((h, i) => term.writeln(`${C.dim}${String(i + 1).padStart(4)}${C.reset}  ${h}`));
            break;
          case "ls": {
            const prefix = action.path ? `${action.path}/` : "";
            const folders = allFolders(Object.keys(ws.files), ws.folders);
            if (action.path && !folders.has(action.path)) {
              term.writeln(`${C.red}ls: ${action.path}: no such directory${C.reset}`);
              break;
            }
            const entries = new Set<string>();
            for (const f of folders) if (f.startsWith(prefix) && !f.slice(prefix.length).includes("/")) entries.add(`${C.blue}${basename(f)}/${C.reset}`);
            for (const f of Object.keys(ws.files)) if (f.startsWith(prefix) && !f.slice(prefix.length).includes("/")) entries.add(basename(f));
            term.writeln([...entries].sort((a, b) => a.replace(/\x1b\[[0-9;]*m/g, "").localeCompare(b.replace(/\x1b\[[0-9;]*m/g, ""))).join("  "));
            break;
          }
          case "cat": {
            const file = ws.files[action.path];
            if (!file) term.writeln(`${C.red}cat: ${action.path}: no such file${C.reset}`);
            else writeOutput(file.content);
            break;
          }
          case "save":
            void ws.save().then((ok) => {
              term.write(`\r\x1b[2K${ok ? `${C.green}✔ Saved (rev ${useWorkspace.getState().revision})` : `${C.red}✘ Save failed`}${C.reset}`);
              writePrompt();
            });
            return;
          case "submit":
            ws.setSubmitOpen(true);
            break;
          case "run":
            if (ws.busy) term.writeln(`${C.yellow}A job is already running.${C.reset}`);
            else {
              running = true;
              term.write("\r\n");
              void ws.runTask("run", null, "terminal");
              return;
            }
            break;
          case "test":
            if (ws.busy) term.writeln(`${C.yellow}A job is already running.${C.reset}`);
            else {
              running = true;
              term.write("\r\n");
              void ws.runTask("test", action.target, "terminal");
              return;
            }
            break;
          case "error":
            term.writeln(`${C.red}${action.message}${C.reset}`);
            break;
        }
        term.write(prompt(currentTask()));
      };

      const complete = () => {
        const ws = useWorkspace.getState();
        const parts = line.split(" ");
        const last = parts[parts.length - 1];
        const candidates = [...Object.keys(ws.files), ...[...allFolders(Object.keys(ws.files), ws.folders)].map((f) => f + "/")]
          .filter((p) => p.startsWith(last))
          .sort();
        if (candidates.length === 1) {
          const add = candidates[0].slice(last.length);
          line += add;
          term.write(add);
        } else if (candidates.length > 1) {
          let common = candidates[0];
          for (const c of candidates) while (!c.startsWith(common)) common = common.slice(0, -1);
          if (common.length > last.length) {
            const add = common.slice(last.length);
            line += add;
            term.write(add);
          } else {
            term.write("\r\n" + candidates.slice(0, 40).join("  ") + "\r\n" + prompt(currentTask()) + line);
          }
        }
      };

      const dataSub = term.onData((data) => {
        if (running) return;
        if (data === "\r") {
          term.write("\r\n");
          const input = line;
          line = "";
          execute(input);
          return;
        }
        if (data === "\x7f" || data === "\b") {
          if (line.length > 0) {
            line = line.slice(0, -1);
            term.write("\b \b");
          }
          return;
        }
        if (data === "\x03") {
          term.write(`^C\r\n${prompt(currentTask())}`);
          line = "";
          return;
        }
        if (data === "\x0c") {
          term.clear();
          return;
        }
        if (data === "\t") {
          complete();
          return;
        }
        if (data === "\x1b[A" || data === "\x1b[B") {
          if (!history.length) return;
          if (data === "\x1b[A") historyIndex = historyIndex === -1 ? history.length - 1 : Math.max(0, historyIndex - 1);
          else historyIndex = historyIndex === -1 ? -1 : historyIndex + 1 >= history.length ? -1 : historyIndex + 1;
          line = historyIndex === -1 ? "" : history[historyIndex];
          term.write(`\r\x1b[2K${prompt(currentTask())}${line}`);
          return;
        }
        if (data.startsWith("\x1b")) return; // ignore other escape sequences
        const printable = data.replace(/[\r\n]+/g, " ").replace(/[\x00-\x1f]/g, "");
        line += printable;
        term.write(printable);
      });

      const ro = new ResizeObserver(() => {
        try {
          fit.fit();
        } catch {
          /* host hidden */
        }
      });
      ro.observe(hostRef.current);

      cleanup = () => {
        unsubscribe();
        dataSub.dispose();
        ro.disconnect();
        term.dispose();
      };
    })();

    return () => {
      disposed = true;
      cleanup?.();
      termRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!visible) return;
    requestAnimationFrame(() => {
      try {
        fitRef.current?.fit();
      } catch {
        /* ignore */
      }
      termRef.current?.focus();
    });
  }, [visible]);

  return <div ref={hostRef} className="terminal-host h-full w-full" aria-label={`Terminal for ${taskId}`} />;
}
