// Workspace path helpers. Rules mirror services/api/app/services/paths.py.

const SEGMENT = /^[A-Za-z0-9_.-]{1,100}$/;
const RESERVED_TOP_LEVEL = new Set([".tmp", "hidden_tests"]);

export function validateName(name: string): string | null {
  if (!name) return "Name is required.";
  if (name === "." || name === "..") return "Name is not allowed.";
  if (!SEGMENT.test(name)) return "Use letters, numbers, '.', '-' or '_' only.";
  return null;
}

export function validatePath(path: string): string | null {
  if (!path || path.length > 200) return "Path is too long.";
  const parts = path.split("/");
  if (parts.length > 10) return "Folders are nested too deeply.";
  for (const part of parts) {
    const err = validateName(part);
    if (err) return err;
  }
  if (RESERVED_TOP_LEVEL.has(parts[0])) return `'${parts[0]}' is reserved by the sandbox.`;
  return null;
}

export const dirname = (path: string): string => (path.includes("/") ? path.slice(0, path.lastIndexOf("/")) : "");
export const basename = (path: string): string => path.slice(path.lastIndexOf("/") + 1);
export const joinPath = (dir: string, name: string): string => (dir ? `${dir}/${name}` : name);

export function isInside(path: string, folder: string): boolean {
  return path === folder || path.startsWith(`${folder}/`);
}

export interface TreeNode {
  name: string;
  path: string;
  kind: "file" | "folder";
  children: TreeNode[];
}

/** Build a sorted tree (folders first, then files, alphabetical) from file paths plus explicit folders. */
export function buildTree(filePaths: string[], folders: string[]): TreeNode[] {
  const root: TreeNode = { name: "", path: "", kind: "folder", children: [] };
  const folderIndex = new Map<string, TreeNode>([["", root]]);

  const ensureFolder = (path: string): TreeNode => {
    const existing = folderIndex.get(path);
    if (existing) return existing;
    const parent = ensureFolder(dirname(path));
    const node: TreeNode = { name: basename(path), path, kind: "folder", children: [] };
    parent.children.push(node);
    folderIndex.set(path, node);
    return node;
  };

  for (const folder of folders) ensureFolder(folder);
  for (const file of filePaths) {
    const parent = ensureFolder(dirname(file));
    parent.children.push({ name: basename(file), path: file, kind: "file", children: [] });
  }

  const sort = (node: TreeNode) => {
    node.children.sort((a, b) =>
      a.kind !== b.kind ? (a.kind === "folder" ? -1 : 1) : a.name.localeCompare(b.name, undefined, { sensitivity: "base" }),
    );
    node.children.forEach(sort);
  };
  sort(root);
  return root.children;
}

/** All folders implied by file paths and explicit folders. */
export function allFolders(filePaths: string[], folders: string[]): Set<string> {
  const set = new Set<string>(folders);
  for (const p of filePaths) {
    let d = dirname(p);
    while (d) {
      set.add(d);
      d = dirname(d);
    }
  }
  return set;
}

const LANGUAGES: Record<string, string> = {
  py: "python", md: "markdown", json: "json", ts: "typescript", tsx: "typescript", js: "javascript",
  jsx: "javascript", mjs: "javascript", css: "css", html: "html", yml: "yaml", yaml: "yaml", toml: "ini",
  ini: "ini", cfg: "ini", txt: "plaintext", sql: "sql", sh: "shell", log: "plaintext", csv: "plaintext",
};

export function languageFor(path: string): string {
  const name = basename(path).toLowerCase();
  if (name === "dockerfile") return "dockerfile";
  const ext = name.includes(".") ? name.slice(name.lastIndexOf(".") + 1) : "";
  return LANGUAGES[ext] ?? "plaintext";
}

export function languageLabel(language: string): string {
  const labels: Record<string, string> = {
    python: "Python", markdown: "Markdown", json: "JSON", typescript: "TypeScript", javascript: "JavaScript",
    plaintext: "Plain Text", ini: "INI", yaml: "YAML", shell: "Shell", sql: "SQL", css: "CSS", html: "HTML",
    dockerfile: "Dockerfile",
  };
  return labels[language] ?? language;
}

/** fnmatch-style glob supporting * and ? within one segment (used for test_target_glob). */
export function matchGlob(path: string, glob: string): boolean {
  const re = new RegExp(
    "^" + glob.replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*/g, "[^/]*").replace(/\?/g, "[^/]") + "$",
  );
  return re.test(path);
}
