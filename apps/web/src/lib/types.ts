// Mirrors services/api/app/schemas.py

export type TaskStatus = "not_started" | "in_progress" | "passing" | "submitted";

export interface TaskProgress {
  status: TaskStatus;
  revision: number | null;
  tests_passed: number | null;
  tests_total: number | null;
  last_submitted_at: string | null;
}

export interface TaskSummary {
  id: string;
  title: string;
  type: string;
  language: string;
  difficulty: string;
  estimated_minutes: number;
  summary: string;
  progress: TaskProgress | null;
}

export interface TaskDetail extends TaskSummary {
  version: number;
  instructions: string;
  acceptance_criteria: string[];
  open_files: string[];
  run_label: string;
  test_label: string;
  test_target_glob: string;
  protected_paths: string[];
}

export interface FileEntry {
  path: string;
  content: string;
}

export interface WorkspaceData {
  task_id: string;
  revision: number;
  files: FileEntry[];
  folders: string[];
  saved_at: string;
}

export interface SessionInfo {
  session_id: string;
  display_name: string | null;
  created_at: string;
}

export type TestCaseStatus = "passed" | "failed" | "error" | "skipped";

export interface TestCase {
  name: string;
  classname: string;
  status: TestCaseStatus;
  message: string;
  details: string;
  duration_ms: number;
}

export interface TestSummary {
  total: number;
  passed: number;
  failed: number;
  errors: number;
  skipped: number;
  cases: TestCase[];
}

export type RunMode = "run" | "test";
export type RunStatus = "queued" | "running" | "completed" | "failed" | "timed_out";

export interface RunResult {
  run_id: string;
  task_id: string;
  mode: RunMode;
  target: string | null;
  status: RunStatus;
  exit_code: number | null;
  stdout: string;
  stderr: string;
  stdout_truncated: boolean;
  stderr_truncated: boolean;
  duration_ms: number | null;
  limits_hit: string[];
  tests: TestSummary | null;
  error_code: string | null;
  workspace_revision: number;
  created_at: string;
  completed_at: string | null;
}

export interface TestCounts {
  total: number;
  passed: number;
  failed: number;
  errors: number;
  skipped: number;
}

export interface SubmissionResult {
  submission_id: string;
  task_id: string;
  status: string;
  grading_status: "pending" | "graded" | "error";
  workspace_revision: number;
  submitted_at: string;
  public_tests: TestCounts | null;
}

/** GET /api/v1/admin/submissions (X-Admin-Token): everything a reviewer needs, hidden results included. */
export interface EvaluatorSubmission extends SubmissionResult {
  files: FileEntry[];
  session_id: string;
  display_name: string | null;
  hidden_tests: TestSummary | null;
  public_test_cases: TestSummary | null;
  grading_output: string;
}

export interface ReadyStatus {
  status: "ok" | "degraded";
  database: boolean;
  runner: boolean;
}
