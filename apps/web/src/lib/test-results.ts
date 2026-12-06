/** pytest JUnit classname → test file: "tests.test_pricing.TestX" → "tests/test_pricing.py". */
export function fileFromClassname(classname: string): string {
  const parts = classname.split(".");
  const idx = parts.findIndex((p) => p.startsWith("test_"));
  return idx >= 0 ? parts.slice(0, idx + 1).join("/") + ".py" : classname || "tests";
}
