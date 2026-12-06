// The terminal is not a shell: it maps a few familiar commands to sandbox actions.
// Command text is never sent to the server, only an allowed mode (and an optional test file).
import { matchGlob } from "./paths";

export type TerminalAction =
  | { kind: "help" }
  | { kind: "clear" }
  | { kind: "ls"; path: string }
  | { kind: "cat"; path: string }
  | { kind: "pwd" }
  | { kind: "history" }
  | { kind: "run" }
  | { kind: "test"; target: string | null }
  | { kind: "submit" }
  | { kind: "save" }
  | { kind: "noop" }
  | { kind: "error"; message: string };

export interface CommandContext {
  runLabel: string; // e.g. "python main.py"
  testTargetGlob: string; // e.g. "tests/test_*.py"
  fileExists: (path: string) => boolean;
}

function tokenize(input: string): string[] {
  return input.trim().split(/\s+/).filter(Boolean);
}

export function parseCommand(input: string, ctx: CommandContext): TerminalAction {
  const raw = input.trim();
  if (!raw) return { kind: "noop" };
  const tokens = tokenize(raw);
  const [cmd, ...args] = tokens;
  const normalized = tokens.join(" ");

  if (normalized === ctx.runLabel || normalized === "run" || normalized === "npm start") return { kind: "run" };

  switch (cmd) {
    case "help":
    case "?":
      return { kind: "help" };
    case "clear":
    case "cls":
      return { kind: "clear" };
    case "pwd":
      return { kind: "pwd" };
    case "history":
      return { kind: "history" };
    case "submit":
      return { kind: "submit" };
    case "save":
      return { kind: "save" };
    case "ls":
    case "dir":
      return { kind: "ls", path: (args.find((a) => !a.startsWith("-")) ?? "").replace(/^\.\/?/, "").replace(/\/$/, "") };
    case "cat":
    case "type":
      if (!args[0]) return { kind: "error", message: "usage: cat <file>" };
      return { kind: "cat", path: args[0].replace(/^\.\//, "") };
  }

  // test | pytest [file] | python -m pytest [file]
  let testArgs: string[] | null = null;
  if (cmd === "test" || cmd === "pytest") testArgs = args;
  else if (cmd === "python" && args[0] === "-m" && args[1] === "pytest") testArgs = args.slice(2);
  if (testArgs) {
    const files = testArgs.filter((a) => !a.startsWith("-"));
    if (files.length === 0 || (files.length === 1 && (files[0] === "tests" || files[0] === "tests/"))) {
      return { kind: "test", target: null };
    }
    if (files.length > 1) return { kind: "error", message: "run one test file at a time, or all tests with 'pytest'" };
    const target = files[0].replace(/^\.\//, "").split("::")[0];
    if (!matchGlob(target, ctx.testTargetGlob)) {
      return { kind: "error", message: `test files must match ${ctx.testTargetGlob}` };
    }
    if (!ctx.fileExists(target)) return { kind: "error", message: `file not found: ${target}` };
    return { kind: "test", target };
  }

  if (cmd === "python" || cmd === "python3") {
    return { kind: "error", message: `this task runs with '${ctx.runLabel}' (or just 'run')` };
  }
  return { kind: "error", message: `${cmd}: command not available in this sandbox. Type 'help' for the list.` };
}
