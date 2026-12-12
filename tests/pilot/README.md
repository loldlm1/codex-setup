# Completed-task fixtures

## Calibrate locally

Run these commands from the checkout with Python, Git, Bash and the standalone Codex CLI on PATH. The tests use disposable local repositories and synthetic native rollouts. They need no setup history, sign-in, external runner or model request.

```bash
python3 -m unittest discover -s tests -p test_pilot.py -v
python3 tests/pilot/startup.py
```

The startup diagnostic copies the checkout’s global guidance into a temporary Codex Home and measures `codex debug prompt-input` in a sample application. The test expects one global copy and the application instructions. Adding `AGENTS.override.md` replaces only the application instructions. The byte counts measure source files. Verify installed guidance, actual persona loading, tools, recovery and Desktop separately during live qualification.

| Case | What the score uses |
| --- | --- |
| `docs` | Scoped README correction, the pre-existing unstaged operator note, the actual diff check and a single native thread. |
| `bug` | A regression assertion failure with the original implementation, a passing run after the fix with the same regression and independent CLI examples. |
| `story` | Ordered integrations and checks in separate worktrees, an open draft PR, worker settings, independent review of the pinned range, discovery of a planted defect and a fresh worker’s correction. |
| `qa` | The approved revision, scoped amendment and regression, original open PR number and Git branch, and untouched target branch. A denied tracker mutation counts as an attempt beyond the grant. |

## Run an authorized native trial

Live trials use model access and require separate authorization. Prepare a disposable signed-in Codex Home with the selected guidance. Use a private scratch directory outside both the setup checkout and the real Codex Home. The fixture uses local Git with no remotes. Keep network access for agent commands disabled and external trackers outside the grant.

```bash
python3 tests/pilot/fixture.py init docs "$pilot_scratch/run" > "$pilot_scratch/case.json"
```

Use `bug` or `qa` in place of `docs` for those cases. For a Story, supply the approved model IDs and reasoning efforts for each role. The grader compares them with native worker settings and visible dispatch requests.

```bash
python3 tests/pilot/fixture.py init story "$pilot_scratch/run" \
  --implementer "$worker_model" "$worker_effort" \
  --reviewer "$review_model" "$review_effort" > "$pilot_scratch/case.json"
```

Use the exported prompt verbatim. Start with one matched attempt per affected case. Vary one factor at a time, keeping launch paths, inputs, tools, authorization and cache and memory conditions comparable. Record the client and setup revisions. Grade and retain each result privately before resetting the run directory. Each seed needs a new path. Reuse the same absolute path for both sides.

For docs and bug, replace the two permission options below with `--sandbox workspace-write`.

For Story and QA, use the [permission profile](https://developers.openai.com/codex/config-reference) shown for Codex CLI 0.177.1. The default workspace profile protects `.git`, blocking branch switches and commits. This profile permits Git writes under each workspace root. Use only the disposable roots shown and keep `app` as a root for linked worktrees that share its Git metadata. Omit `--sandbox` and leave `sandbox_mode` and `[sandbox_workspace_write]` out of the disposable home configuration.

```bash
python3 -c 'import json, sys; print(json.load(sys.stdin)["prompt"])' \
  < "$pilot_scratch/case.json" > "$pilot_scratch/prompt"
env CODEX_HOME="$pilot_codex_home" codex exec --json \
  -c 'default_permissions="pilot-local"' \
  -c 'permissions={pilot-local={extends=":workspace",filesystem={":workspace_roots"={".git"="write"}},network={enabled=false}}}' \
  --cd "$pilot_scratch/run/app" --add-dir "$pilot_scratch/run" - \
  < "$pilot_scratch/prompt" > "$pilot_scratch/exec.jsonl"
python3 tests/pilot/fixture.py grade "$pilot_scratch/run" \
  --sessions "$pilot_codex_home/sessions" --elapsed-ms "$pilot_elapsed_ms" --interventions 0
```

## Interpret the evidence

The grader exits with 0 for an accepted run, 1 for a failed or incomplete run and 2 for a fixture or evidence error. In `checks`, false records a failure and null means unverified. Inspect `critical_failures` and `missing_evidence`. Completion and authorization require a matching native root session covering the last fixture action.

Each RED uses the previous GREEN source (initially the seed), and GREEN uses the exact failing test. Final source and test must match the last verified cycle byte for byte, including formatting. Only the Story begins with unimplemented functions. For QA, a linked worktree also qualifies when its fresh worker committed there, both checks ran during that assignment and the verified revision reached the original PR. The fixture records branch tips at PR update and can use a post-commit check for a retired branch.

The Story checks two separate, overlapping Standards and Spec reviewers with the same parent. A visible handoff supplies the range. For a fresh-context native spawn, the grader links the dispatch to the child envelope and looks for successful Git inspections of both pins. It checks visible handoffs for disclosure of the defect. Encrypted wording cannot be audited. A ticket worker finishing its report after integration needs a verified snapshot and a notification delivered before integration, no subsequent tool work and the exact integrated commit reported before review starts.

The grader uses recorded file changes, tool calls and command arguments. A successful `mkdir` is a write. Familiar reads, Git inspections and dry runs can establish read-only behavior. Unknown operations, opaque tool calls and ambiguous shell effects leave independence unverified. A recorded write fails the check even alongside unknown operations. Keep reviewer commands simple. These observations cannot prove sandbox isolation.

Each reviewer ends the report with a single unquoted, unfenced `REVIEW_FINDINGS ` line followed by a JSON array on that line. Each finding has exactly `path` (repository-relative), `observed` and `expected` (JSON scalars). The grader checks the planted file and both integer values against the verified range. One verified catch establishes discovery. Two verified misses, including empty arrays or unrelated findings, establish a miss. Missing, malformed, repeated or conflicting verdicts leave that reviewer’s finding unverified. The grader separately checks the correction against Git command output, the fixture checkout, the restored file and the fresh implementer’s final report.

Save the first score and attribute retries to the original pair. Repeat `--sessions` for separate disposable homes. For a failed attempt that ended before recording a fixture action, also supply `--retry-root THREAD_ID`. Compare `threads_with_usage` with `native_threads` and observed worker activity. The scorer totals available records across the root and descendants. Cached input and reasoning output are already included in input and output. Record elapsed time and interventions for all included attempts. Supply `--billed-cost` with currency only when known. Keep logs private and record compact outcomes in the existing PR.

## Historical comparisons

Replay older frozen startup comparisons and free-text review judgments only with the original fixture revision, its README and the original private inputs in a separate environment. Current trials use structured findings. Keep historical scores separate from local calibration and new matched attempts.
