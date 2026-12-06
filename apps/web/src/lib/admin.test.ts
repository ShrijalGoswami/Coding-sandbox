import { describe, expect, it } from "vitest";
import {
  attemptsOf, candidateName, filterSubmissions, latestPerCandidate, outcomeOf, overallScore, scoreText, statsOf,
} from "./admin";
import { fileFromClassname } from "./test-results";
import type { EvaluatorSubmission, TestSummary } from "./types";

function summary(passed: number, total: number): TestSummary {
  return { total, passed, failed: total - passed, errors: 0, skipped: 0, cases: [] };
}

function sub(over: Partial<EvaluatorSubmission> & { submission_id: string }): EvaluatorSubmission {
  return {
    task_id: "debugging-basics",
    status: "submitted",
    grading_status: "graded",
    workspace_revision: 3,
    submitted_at: "2026-12-06T10:00:00Z",
    public_tests: { total: 11, passed: 11, failed: 0, errors: 0, skipped: 0 },
    files: [],
    session_id: "aaaa-1111",
    display_name: "Ada",
    hidden_tests: summary(25, 25),
    public_test_cases: summary(11, 11),
    grading_output: "",
    ...over,
  };
}

describe("outcomeOf", () => {
  it("passes only when every public and hidden test passes", () => {
    expect(outcomeOf(sub({ submission_id: "1" }))).toBe("passing");
    expect(outcomeOf(sub({ submission_id: "2", hidden_tests: summary(24, 25) }))).toBe("failing");
    expect(outcomeOf(sub({ submission_id: "3", public_test_cases: summary(10, 11) }))).toBe("failing");
  });
  it("reports grading errors and pending grades", () => {
    expect(outcomeOf(sub({ submission_id: "1", grading_status: "error" }))).toBe("error");
    expect(outcomeOf(sub({ submission_id: "2", grading_status: "pending" }))).toBe("pending");
  });
  it("does not call a run with no public tests a pass", () => {
    expect(outcomeOf(sub({ submission_id: "1", public_test_cases: summary(0, 0), public_tests: null }))).toBe("failing");
  });
});

describe("scores", () => {
  it("adds public and hidden results", () => {
    expect(overallScore(sub({ submission_id: "1", hidden_tests: summary(20, 25) }))).toEqual({ passed: 31, total: 36 });
    expect(scoreText(null)).toBe("–");
    expect(scoreText({ passed: 3, total: 9 })).toBe("3/9");
  });
  it("names anonymous candidates", () => {
    expect(candidateName(sub({ submission_id: "1", display_name: "  " }))).toBe("Anonymous candidate");
    expect(candidateName(sub({ submission_id: "2", display_name: "Grace" }))).toBe("Grace");
  });
});

describe("resubmissions", () => {
  const first = sub({ submission_id: "first", submitted_at: "2026-12-06T09:00:00Z", hidden_tests: summary(10, 25) });
  const second = sub({ submission_id: "second", submitted_at: "2026-12-06T09:30:00Z" });
  const otherTask = sub({ submission_id: "api", task_id: "api-development", submitted_at: "2026-12-06T08:00:00Z" });
  const otherCandidate = sub({ submission_id: "bob", session_id: "bbbb-2222", display_name: "Bob", submitted_at: "2026-12-06T07:00:00Z" });
  const all = [first, otherTask, second, otherCandidate];

  it("keeps only the latest submission per candidate and task, newest first", () => {
    expect(latestPerCandidate(all).map((s) => s.submission_id)).toEqual(["second", "api", "bob"]);
  });
  it("lists attempts oldest first", () => {
    expect(attemptsOf(all, second).map((s) => s.submission_id)).toEqual(["first", "second"]);
  });
  it("filters by task, name and session id", () => {
    const base = { taskId: "all", query: "", latestOnly: false };
    expect(filterSubmissions(all, base)).toHaveLength(4);
    expect(filterSubmissions(all, { ...base, taskId: "api-development" }).map((s) => s.submission_id)).toEqual(["api"]);
    expect(filterSubmissions(all, { ...base, query: "BOB" }).map((s) => s.submission_id)).toEqual(["bob"]);
    expect(filterSubmissions(all, { ...base, query: "bbbb" }).map((s) => s.submission_id)).toEqual(["bob"]);
    expect(filterSubmissions(all, { ...base, latestOnly: true, query: "ada" }).map((s) => s.submission_id))
      .toEqual(["second", "api"]);
  });
  it("counts candidates and passing latest submissions", () => {
    expect(statsOf(all)).toEqual({ candidates: 2, submissions: 4, passing: 3 });
  });
});

describe("fileFromClassname", () => {
  it("maps public and hidden test classes to files", () => {
    expect(fileFromClassname("tests.test_pricing")).toBe("tests/test_pricing.py");
    expect(fileFromClassname("tests.test_pricing.TestTotals")).toBe("tests/test_pricing.py");
    expect(fileFromClassname("hidden_tests.test_hidden_pricing")).toBe("hidden_tests/test_hidden_pricing.py");
    expect(fileFromClassname("")).toBe("tests");
  });
});
