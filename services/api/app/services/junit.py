"""Parse pytest JUnit XML (produced by candidate-controlled processes, so parsed with defusedxml)."""

from __future__ import annotations

from typing import Any

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

MAX_CASES = 500


def parse_junit(xml: str | None) -> dict[str, Any] | None:
    if not xml:
        return None
    try:
        root = ElementTree.fromstring(xml)
    except (ElementTree.ParseError, DefusedXmlException, ValueError):
        return None
    cases: list[dict[str, Any]] = []
    for tc in root.iter("testcase"):
        if len(cases) >= MAX_CASES:
            break
        status, message, details = "passed", "", ""
        for child, child_status in (("failure", "failed"), ("error", "error"), ("skipped", "skipped")):
            el = tc.find(child)
            if el is not None:
                status = child_status
                message = (el.get("message") or "").strip()
                details = (el.text or "").strip()
                break
        try:
            duration_ms = int(float(tc.get("time") or 0) * 1000)
        except ValueError:
            duration_ms = 0
        cases.append({
            "name": (tc.get("name") or "")[:300],
            "classname": (tc.get("classname") or "")[:300],
            "status": status,
            "message": message[:1000],
            "details": details[:6000],
            "duration_ms": duration_ms,
        })
    return summarize(cases)


def summarize(cases: list[dict[str, Any]]) -> dict[str, Any]:
    count = {s: sum(1 for c in cases if c["status"] == s) for s in ("passed", "failed", "error", "skipped")}
    return {"total": len(cases), "passed": count["passed"], "failed": count["failed"],
            "errors": count["error"], "skipped": count["skipped"], "cases": cases}


def split_public_hidden(summary: dict[str, Any] | None) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if summary is None:
        return None, None
    public = [c for c in summary["cases"] if not c["classname"].startswith("hidden_tests")]
    hidden = [c for c in summary["cases"] if c["classname"].startswith("hidden_tests")]
    return summarize(public), summarize(hidden)


def counts(summary: dict[str, Any] | None) -> dict[str, int] | None:
    if summary is None:
        return None
    return {k: summary[k] for k in ("total", "passed", "failed", "errors", "skipped")}
