import { describe, expect, it } from "vitest";
import { decodeBase64Utf8, encodeBase64Utf8 } from "./encoding";

describe("base64 UTF-8 transport encoding", () => {
  it("round-trips source code, unicode and empty strings", () => {
    for (const text of ["", "print('hi')\n", "SELECT * FROM notes; -- ✓ ünïcode 🚀", "<script>alert(1)</script>"]) {
      expect(decodeBase64Utf8(encodeBase64Utf8(text))).toBe(text);
    }
  });

  it("matches the standard encoding the API decodes", () => {
    expect(encodeBase64Utf8("é")).toBe("w6k=");
  });

  it("handles files larger than one chunk", () => {
    const big = "x = 1\n".repeat(40_000); // 240 KB
    expect(decodeBase64Utf8(encodeBase64Utf8(big))).toBe(big);
  });
});
