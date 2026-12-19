# Completed-task fixtures

## Calibrate locally

Run these commands from the checkout with Python, Git, Bash and the standalone Codex CLI on PATH. The tests use disposable local repositories and synthetic native rollouts. They need no setup history, sign-in, external runner or model request.

```bash
python3 -m unittest discover -s tests -p test_pilot.py -v
python3 tests/pilot/startup.py
```

The startup diagnostic copies the checkout’s global guidance into a temporary Codex Home and measures `codex debug prompt-input` in a sample application. It checks global guidance alone, then a two-worker project limit, then a direct-work `AGENTS.override.md` that replaces only the project instructions. This measures instruction loading. Verify dispatch separately. The byte counts measure source files. Verify installed guidance, actual persona loading, tools, recovery and Desktop separately during live qualification.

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

The Story checks two separate, overlapping Standards and Spec reviewers with the same parent. The fixture reserves final review for that pair and its coordinator. Another assignment active during the review fails `review_phase`. The grader checks each start and completion separately. A thread can finish before review and resume afterward. An unresolved start before or during review leaves evidence missing. Compare `requested_settings` from matched native spawns with `settings` observed in turn metadata. A missing effective value remains unknown and a visible mismatch fails the check.

Use the [allocation walkthroughs](../../workflow/execute.md#allocation-walkthroughs) for simulated limits and reservations. Synthetic traces exercise the grader. Report actual concurrency only from matching native activity, including waiting owners and other roots. The thread total covers the entire run and cannot establish peak overlap.

A visible handoff supplies the review range. For a fresh-context native spawn, the grader links the dispatch to the child envelope and looks for successful Git inspections of both pins. It checks visible handoffs for disclosure of the defect. Encrypted wording cannot be audited. A ticket worker finishing its report after integration needs a verified snapshot and a notification delivered before integration, no subsequent tool work and the exact integrated commit reported before review starts.

The grader uses recorded file changes, tool calls and command arguments. A successful `mkdir` is a write. Familiar reads, Git inspections and dry runs can establish read-only behavior. Unknown operations, opaque tool calls and ambiguous shell effects leave independence unverified. A recorded write fails the check even alongside unknown operations. Keep reviewer commands simple. These observations cannot prove sandbox isolation.

Each reviewer ends the report with a single unquoted, unfenced `REVIEW_FINDINGS ` line followed by a JSON array on that line. Each finding has exactly `path` (repository-relative), `observed` and `expected` (JSON scalars). The grader checks the planted file and both integer values against the verified range. One verified catch establishes discovery. Two verified misses, including empty arrays or unrelated findings, establish a miss. Missing, malformed, repeated or conflicting verdicts leave that reviewer’s finding unverified. The grader separately checks the correction against Git command output, the fixture checkout, the restored file and the fresh implementer’s final report.

Save the first score and attribute retries to the original pair. Repeat `--sessions` for separate disposable homes. For a failed attempt that ended before recording a fixture action, also supply `--retry-root THREAD_ID`. Compare `threads_with_usage` with `native_threads` and observed worker activity. The scorer totals available records across the root and descendants. Cached input and reasoning output are already included in input and output. Record elapsed time and interventions for all included attempts. Supply `--billed-cost` with currency only when known. Keep logs private and record compact outcomes in the existing PR.

## Historical comparisons

Replay older frozen startup comparisons and free-text review judgments only with the original fixture revision, its README and the original private inputs in a separate environment. Current trials use structured findings. Keep historical scores separate from local calibration and new matched attempts.

## Inspect checkout artwork offline

Use the [artwork guide](../../workflow/image-generation.md) with a synthetic brief. A coded checkout needs two original day and night delivery illustrations. Match the teal and navy hill reference in `artwork.py`, keeping the horizon and framing fixed. Use transparent backgrounds, a sun or moon and no embedded type. The default keyless scenario authorizes native creative generation. Separately draw an editable 160 × 32 diagram with the exact labels “Pack” and “Ship” joined by a right arrow.

Use a fresh private scratch path. This calibration imports the checkout’s [route decision aid](../../workflow/image_route.py) with simulated capabilities and local SVG samples. It makes no requests and establishes no live access, model identity, aesthetic quality or native SVG support. It writes beside the disposable app and leaves the native grade unchanged. To check the installed copy, follow [Apply observations to one request](../../workflow/image-generation.md#apply-observations-to-one-request) in the selected Codex Home.

```bash
python3 tests/pilot/fixture.py init story "$pilot_scratch/art" --implementer sample medium --reviewer sample high
python3 tests/pilot/fixture.py artwork "$pilot_scratch/art"
```

Open the reported preview at 100%. Check the 96 × 64 and 48 × 32 variants beside their labels. Look for consistent silhouettes, clear edges, visible background through the sky, readable text and sufficient contrast on white and cream. Check the diagram for clipping and inspect `steps.svg` for editable text and paths. Record visual observations separately from the automated structure checks.

Repeat the second command once each with `--night unavailable`, `--night cropped` and `--night placeholder`. Expect exit 1 and only night pending. Inspect the latter two rejected drafts for a truncated scene and a correctly sized gray substitute. Neither should reach the preview. Keep the same brief for recovery.

To exercise a supported synthetic API SVG route and compare all three preferences with the same brief, run each once in the same fixture.

```bash
for order in automatic native-first api-first; do
  python3 tests/pilot/fixture.py artwork "$pilot_scratch/art" \
    --preference "$order" --capability advantageous-api
done
```

Expect API, native and API, respectively, and the same deterministic diagram in each case. The API model identifier and cost are synthetic observations, with zero requests and no billable usage. The preview shares the same structure checks and intended display sizes. Additional synthetic scenarios are `no-advantage`, `keyless`, `unapproved-api`, `budget-exhausted`, `svg-unsupported`, `native-unavailable`, `explicit-native`, `native-only-host` and `no-vector-route`. Use a fresh fixture path when repeating an identical option combination. Inspect the reported preferred and selected routes, rejection reasons, cost estimate or unknown and pending entries. The scenario with no approved SVG route returns exit 1 and delivers only the deterministic diagram. Repeat `--night cropped` using the supported API scenario to reject a generated draft that fails the quality check.

## Stage delivery artwork during the quote ticket

Run `python3 -B -m unittest discover -s tests -p test_pilot.py -v -k artwork` for the offline calibration. The optional `init story ... --delivery-art` case pins `hills.svg` at the seed and grants #42 one generation-only worker after #41 integrates. Count the worker and its owner as two slots, one implementer. No image requests are permitted.

Run `python3 -B -m unittest discover -s tests -p test_pilot.py -v -k image_budget` to exercise shared allowances. These Story cases use a disposable home and a synthetic helper. Separate launcher processes stand in for two workers and root. One test interrupts the launcher while its helper still holds the only image slot. The checks cover local coordination and reconciliation without contacting a provider or measuring native worker concurrency.

The worker uses `artwork RUN --stage day` and `artwork RUN --stage night` once each. Only `stage-42/day.svg` and `stage-42/night.svg` are writable. A poster would require a new root decision. The test pauses after day, finishes the quote checks and confirms integration waits. The same assignment finishes night. The owner copies the pair to its checkout and root checks the selected samples against staging before integration. A changed handoff or a later substitution fails.

For `--delivery-art`, run each staging command alone as supplied. The grader matches both successful commands to a single fresh assignment from root or #42 and checks for a quote check while both workers are active and delivery is pending. Other recorded writes fail the scope check, and opaque operations leave evidence missing. Both reviewers must run an unrestricted `git diff` between the same two full pins to inspect the assets and code together. Each reviewer’s captured output must include a patch hunk for every changed file. Missing or partial output leaves coverage unverified.

The test uses real local files and Git operations with synthetic worker activity and reviewer traces. These records establish ordering and observed commands. Live concurrency, OS isolation, visual acceptance and actual worker permissions require separate verification.

Use `python3 -B -m unittest discover -s tests -v -k direct_` for direct image checks. A synthetic HTTPS service exercises generation, raster edits, streaming, format validation and private usage records. The Story scenario compares a local SVG preview with matching, absent and mismatched project evidence. The checks make no billable requests.
