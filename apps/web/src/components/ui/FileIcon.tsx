import { Braces, File, FileCode, FileText, Folder, FolderOpen, Settings2 } from "lucide-react";

export function FileIcon({ name, size = 14 }: { name: string; size?: number }) {
  const lower = name.toLowerCase();
  if (lower.endsWith(".py")) return <FileCode size={size} className="shrink-0 text-[#6aa5e8]" />;
  if (lower.endsWith(".md")) return <FileText size={size} className="shrink-0 text-[#7fb3d5]" />;
  if (lower.endsWith(".json")) return <Braces size={size} className="shrink-0 text-[#d8b26a]" />;
  if (lower.endsWith(".ts") || lower.endsWith(".tsx") || lower.endsWith(".js")) return <FileCode size={size} className="shrink-0 text-[#d8c36a]" />;
  if (/\.(ini|cfg|toml|ya?ml)$/.test(lower) || lower.startsWith(".")) return <Settings2 size={size} className="shrink-0 text-ide-muted" />;
  return <File size={size} className="shrink-0 text-ide-muted" />;
}

export function FolderIcon({ open, size = 14 }: { open: boolean; size?: number }) {
  return open ? (
    <FolderOpen size={size} className="shrink-0 text-[#c7a35a]" />
  ) : (
    <Folder size={size} className="shrink-0 text-[#c7a35a]" />
  );
}
