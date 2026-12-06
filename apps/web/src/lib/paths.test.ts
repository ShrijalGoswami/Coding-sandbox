import { describe, expect, it } from "vitest";
import { buildTree, languageFor, matchGlob, validatePath } from "./paths";

describe("validatePath", () => {
  it("accepts normal paths", () => {
    expect(validatePath("src/app/main.py")).toBeNull();
    expect(validatePath(".gitignore")).toBeNull();
  });
  it("rejects traversal, absolute, empty segments and reserved roots", () => {
    for (const bad of ["../x", "/etc/passwd", "a//b", "a/./b", "a\\b", "hidden_tests/x.py", ".tmp/a", "a b.py"]) {
      expect(validatePath(bad)).not.toBeNull();
    }
  });
});

describe("buildTree", () => {
  it("sorts folders first and includes empty folders", () => {
    const tree = buildTree(["b.py", "a/x.py", "README.md"], ["empty"]);
    expect(tree.map((n) => n.name)).toEqual(["a", "empty", "b.py", "README.md"]);
    expect(tree[0].children[0].path).toBe("a/x.py");
  });
});

describe("languageFor / matchGlob", () => {
  it("maps extensions", () => {
    expect(languageFor("app/main.py")).toBe("python");
    expect(languageFor("README.md")).toBe("markdown");
    expect(languageFor("noext")).toBe("plaintext");
  });
  it("matches single-segment globs", () => {
    expect(matchGlob("tests/test_api.py", "tests/test_*.py")).toBe(true);
    expect(matchGlob("tests/sub/test_api.py", "tests/test_*.py")).toBe(false);
    expect(matchGlob("main.py", "tests/test_*.py")).toBe(false);
  });
});
