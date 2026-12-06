import { describe, expect, it } from "vitest";
import { parseCommand } from "./terminal-commands";

const ctx = {
  runLabel: "python main.py",
  testTargetGlob: "tests/test_*.py",
  fileExists: (p: string) => p === "tests/test_pricing.py",
};

describe("parseCommand", () => {
  it("maps run commands", () => {
    expect(parseCommand("python main.py", ctx)).toEqual({ kind: "run" });
    expect(parseCommand("  run ", ctx)).toEqual({ kind: "run" });
  });
  it("maps test commands with optional target", () => {
    expect(parseCommand("pytest", ctx)).toEqual({ kind: "test", target: null });
    expect(parseCommand("python -m pytest -q", ctx)).toEqual({ kind: "test", target: null });
    expect(parseCommand("pytest tests/test_pricing.py", ctx)).toEqual({ kind: "test", target: "tests/test_pricing.py" });
    expect(parseCommand("pytest tests/test_pricing.py::test_x", ctx)).toEqual({ kind: "test", target: "tests/test_pricing.py" });
    expect(parseCommand("pytest tests/test_missing.py", ctx).kind).toBe("error");
    expect(parseCommand("pytest main.py", ctx).kind).toBe("error");
  });
  it("never turns arbitrary input into an execution", () => {
    for (const cmd of ["rm -rf /", "bash", "curl example.com", "python -c 'print(1)'", "python other.py", "sh -c ls"]) {
      expect(parseCommand(cmd, ctx).kind).toBe("error");
    }
  });
  it("handles local commands", () => {
    expect(parseCommand("ls tests/", ctx)).toEqual({ kind: "ls", path: "tests" });
    expect(parseCommand("cat ./main.py", ctx)).toEqual({ kind: "cat", path: "main.py" });
    expect(parseCommand("", ctx)).toEqual({ kind: "noop" });
  });
});
