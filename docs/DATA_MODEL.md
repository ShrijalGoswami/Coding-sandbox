# Data Model

Proposed relational model. Use migrations and foreign keys in implementation.

## Entities

### `assessment_sessions`
- `id` UUID primary key
- `display_name` nullable
- `created_at` timestamp
- `expires_at` nullable
- `status` (`active`, `expired`, `closed`)

### `tasks`
- `id` string primary key (stable slug)
- `title`
- `summary`
- `description` or reference to versioned task content
- `language`
- `difficulty`
- `task_version`
- `is_active`
- `created_at`, `updated_at`

### `workspaces`
- `id` UUID primary key
- `session_id` foreign key
- `task_id` foreign key
- `revision` integer
- `files_json` JSONB or normalized file rows
- `saved_at`
- unique (`session_id`, `task_id`)

For an MVP with small workspaces, JSONB is acceptable. Enforce strict size and path limits. For larger workspaces, use normalized `workspace_files` rows or object storage.

### `runs`
- `id` UUID primary key
- `session_id` foreign key
- `task_id` foreign key
- `workspace_revision`
- `mode` (`run`, `test`)
- `status`
- `exit_code` nullable
- `stdout` bounded text
- `stderr` bounded text
- `duration_ms`
- `test_summary` JSONB nullable
- `created_at`, `completed_at`

### `submissions`
- `id` UUID primary key
- `session_id` foreign key
- `task_id` foreign key
- `workspace_revision`
- `files_snapshot` JSONB or immutable object reference
- `status` (`submitted`)
- `submitted_at`

## Relationships

```mermaid
erDiagram
    ASSESSMENT_SESSIONS ||--o{ WORKSPACES : owns
    TASKS ||--o{ WORKSPACES : has
    ASSESSMENT_SESSIONS ||--o{ RUNS : starts
    TASKS ||--o{ RUNS : runs
    ASSESSMENT_SESSIONS ||--o{ SUBMISSIONS : creates
    TASKS ||--o{ SUBMISSIONS : receives
```

## Data integrity rules

- A session may only access its own workspaces, runs, and submissions.
- Task IDs must resolve to active task definitions.
- Workspace revision increments on each successful save.
- Save requires expected revision to prevent lost updates.
- Submission snapshot is immutable.
- Run output is size-capped and retained for a defined period.
- Expired sessions cannot save, run, or submit.
