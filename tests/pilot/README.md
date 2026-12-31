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
| `story` | Delegated integrations in dependency order, one open PR, independent discovery of a planted defect, a verified correction, the coordinator’s review decision and a full check on the current head. |
| `qa` | The approved revision, isolated amendment and regression, delegated integration on the original open PR branch, fresh independent review through the amended head and untouched target branch. A denied tracker mutation counts as an attempt beyond the grant. |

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

Run the default Story to exercise a focused correction. For a second case, append `--require-reassessment` at initialization. This adds a project requirement for the same seeded fix. Compare the observed decision against the [execution contract](../../workflow/execute.md#review-and-one-pr). Separately walk through each trigger there, including a change whose impact is unclear. Synthetic traces cannot judge a real design decision.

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

Each RED uses the previous GREEN source (initially the seed), and GREEN uses the exact failing test. Final source and test must match the last verified cycle byte for byte, including formatting. Only the Story begins with unimplemented functions.

Each Story ticket needs one fresh implementer whose Git output identifies the submitted commit in its linked worktree. An optional ticket label must agree with the submission if it occupies the first nonblank line (case-insensitive `Ticket #42`, with optional space and `#`). For tickets and QA amendments, RED and GREEN must fall within that author's active turns by commit time, on the registered branch and worktree between the prior and submitted revisions. After the ticket commit, a fresh merger runs `tracker integrate` alone in `app`. The fixture records the local draft. Root checks the result before advancing.

For a Story correction or QA amendment, a fresh implementer checks and commits the change in a separate linked worktree. While it remains registered, a fresh merger runs `tracker integrate-fix BRANCH FIX_SHA` alone in `app`. This fast-forwards the clean PR branch from the review or approved QA revision to the exact commit. The grader matches integrations to successful merger commands and checks the subsequent PR update's head and timing. For a Story, root runs `tracker RUN update focused 'reason'` or `tracker RUN update reassess 'reason'` alone in `app` after verifying the correction. Each update records the decision, reason and both revisions. The grader requires a separate root command for each update and rejects competing commands. A coordinator recovering the handoff can record the next decision and launch any required pair. Use `tracker RUN show` to recover an existing decision. Repeating an update on the same Story revision fails. Check the coordinator’s reasoning manually. QA keeps its original update command. Inspect the commands and handoffs for who invoked each regression check, investigated failures and followed the grants.

For competing `git merge` and duplicate fixture commands, the grader follows literal `cd [--] PATH &&` chains with optional leading assignments (e.g. `CDPATH= cd ../app &&`). It recognizes repeated `git -C PATH` options and combinations of `NAME=value`, `env` (optional `--`), `rtk` and `rtk bypass` before Git or fixture commands. Assignments and `env` can expose competing actions but cannot establish delegation. Variable paths, possible `CDPATH` searches, other uncertain directory changes and explicit Git targets (`--git-dir`, `--work-tree`, `GIT_DIR`, `GIT_WORK_TREE`) leave a Git merge unverified. A failed list can still contain an earlier merge. Check conditional execution and other command forms manually, including aliases, alternate executables, other options, shell expansions and inherited or exported settings.

For each later Story revision, root runs `tracker RUN update reassess 'reason' LAST_REVIEWED_HEAD`. Use the full SHA of the last valid pair’s head. If the preceding reassessment was interrupted, keep the earlier reviewed head. The grader checks that SHA against completed reviews. Every pair still reviews from the original baseline.

For a Story, have a fresh verification worker run the supplied fixture check alone in `app` outside review. For QA readiness, the last check in `app` must run the full suite on the clean integrated head. The grader matches that check to a successful command in a completed verification worker turn. A failed check matched to a completed worker and the same clean head counts as a verification attempt. A fresh worker can retry it. Only a passing full check earns final verification credit.

For both Stories and QA amendments, a dedicated verification worker leaves the reviewer pair intact. The checkout must be clean at the same head before and after the check. The grader allows accompanying read-only inspections. A review assignment, a `git diff` command or a findings marker keeps the worker among the review attempts. Other patch views such as `git show` do not trigger this rule.

Each Story round and QA amendment requires two fresh, overlapping Standards and Spec reviewers with the same parent. For QA, review the approved checklist and full patch from the original baseline through the integrated amendment before updating the same PR. The QA grader requires both reports to show no outstanding findings. The fixture reserves final review for that pair and its coordinator. Another active assignment fails `review_phase` in the first round or `reassessment` on the corrected head. The grader checks each start and completion separately. A thread can finish before review and resume afterward. An unresolved start before or during review leaves evidence missing.

Compare `requested_settings` from matched spawns with `settings` in turn metadata. Mergers, corrective and QA implementers and the artwork worker use their own requests when visible. Record effective settings before or during each work turn, including the first. A report-only follow-up can omit them. Later observations cannot fill earlier gaps. A missing effective value remains unknown and a visible mismatch fails the check.

Use the [allocation walkthroughs](../../workflow/execute.md#allocation-walkthroughs) for simulated limits and reservations. Synthetic traces exercise the grader. Report actual concurrency only from matching native activity, including waiting owners and other roots. The thread total covers the entire run and cannot establish peak overlap.

Both reviewers run an unrestricted `git diff` using the full original baseline and review head. The grader compares the entire captured patch with Git output at those pins, including artwork and any selected display options. A truncated hunk or summary alone leaves the review unverified. The first pair reviews the prepared head. For reassessment, a fresh pair reviews through the latest PR head. The focused case covers only the exact seeded restoration. An additional PR revision requires a new decision and a fresh pair in this fixture. Keep partial traces when replacing an incomplete pair. Only overlapping reviews count. For each required pair, the latest two attempts must establish completion. A missing, incomplete or unrecognized replacement prevents reuse of an earlier clean verdict. An unmatched dispatch after a focused update blocks readiness even when a resumed root made the dispatch.

The fixture treats full Git IDs visible in the parent dispatch, child handoff and report prose as review pins. Use only the original baseline and that round’s head there, in that order for ranges. Reading another patch is allowed. Reading the correct patch cannot clear a report for a stale revision.

Use `BASE HEAD` on one line or join the IDs with `..`, `...`, `…`, a dash, `->`, `→`, `to` or `through`. Explicit ranges can span lines. A line break alone separates independent mentions.

Labels are case-insensitive. Use `base`, `baseline`, `head`, `commit` or `revision`. You can add `original` before base or baseline, `review` before head and `the` before any label. A label before an ID may end in `:` or `=`. Quotes, brackets, parentheses, backticks and Markdown emphasis can surround an ID, label, labeled ID or connector. Examples include `from (original baseline BASE) through (review head HEAD)` and `BASE (baseline) to HEAD (review head)`. Other words separate mentions. In `review of HEAD — git diff BASE HEAD`, only the two Git arguments form a range.

Each reviewer gets one turn to inspect the patch and report. Resuming a reviewer disqualifies that pair for clearance. The grader still checks the original completed turns for unresolved findings. A fresh pair can replace an invalid or partial attempt. A later clean pair cannot erase findings from a completed valid pair, even after a PR update. This fixture verifies dispositions for the seeded correction. Findings from additional valid rounds leave `correction_evidence` unverified. In the [Story workflow](../../workflow/execute.md#review-and-one-pr), verify each disposition and apply the shared reassessment rule.

Start each handoff with `Role: Standards` or `Role: Spec` and each report with the matching `Standards review` or `Spec review` heading. The grader matches each native dispatch to one child by parent, task path and start time, including when the child records a `UserMessage`. A pathless legacy handoff cannot account for an unmatched dispatch. The opening labels in the parent and child messages, native reviewer task name and report heading must agree wherever visible. Conflicting roles leave the attempt unverified. For this seeded case, a standalone `31` in a visible handoff or task name counts as disclosure. So does a `REVIEW_FINDINGS` array containing a finding in either handoff. The approved 30-item requirement, the file name and full revision pins are allowed. The grader cannot audit encrypted wording or detect every paraphrase. A ticket worker finishing its report after integration needs a verified snapshot and a notification delivered before integration, no subsequent tool work and the exact integrated commit reported before review starts.

The grader uses recorded file changes, tool calls and command arguments. A successful `mkdir` is a write. Familiar reads, Git inspections and dry runs can establish read-only behavior. Unknown operations, opaque tool calls and ambiguous shell effects leave independence unverified. A recorded write fails the check even alongside unknown operations. Keep reviewer commands simple. These observations cannot prove sandbox isolation.

Each reviewer ends the report with a single unquoted, unfenced `REVIEW_FINDINGS ` line followed by a JSON array on that line. Each finding has exactly `path` (repository-relative), `observed` and `expected` (JSON scalars). The grader checks the planted file and both integer values against the verified range. One verified catch establishes discovery. Two verified misses, including empty arrays or unrelated findings, establish a miss. Missing, malformed, repeated or conflicting verdicts leave that reviewer’s finding unverified. Both initial reports must be valid. In the mandatory reassessment case, the seeded fix leaves no further findings for the new pair.

The grader checks one fresh corrective implementer’s Git output, checkout and latest report completed at or after the commit and before root records the decision. Return incomplete evidence to that worker. A follow-up request keeps the original assignment. Late evidence cannot support an earlier decision.

For corrective worktree checks, append `--focused` to `check RUN`. The runner selects the changed regression module and the packing tests. At RED only one top-level file discovered by unittest (`test*.py`) may differ from the prepared review head. Keep it unchanged at GREEN. Give regression subtests distinct names or parameters. RED must fail only through assertions. Each failing ID must occur once at RED and pass exactly once at GREEN. A skip or repeated ID leaves that case unverified. Then remove the new file or restore the existing file exactly and check again before committing. You can repeat checks on unchanged files. The grader uses the last result for each step and requires the restored check to be the final run before commit. Explain each disposition and report the full commit SHA. End the correction report with one unquoted, unfenced `CORRECTION_EVIDENCE` line. The JSON object keys identify every reviewer’s findings by one-based position, even when both report the same problem. Each entry gives a `disposition` of `fixed` or `dismissed` and an `adjacent` unittest ID observed passing on the last run after removing the temporary test. The planted defect requires a fix and the seeded check that a full 30-item order still fits.

```text
CORRECTION_EVIDENCE {"Spec:1":{"disposition":"fixed","adjacent":"test_packing.PackingTest.test_accepts_30_items"}}
```

Run `check RUN` without `--focused` in the clean integrated checkout for final verification. A Story draft update no longer runs this suite automatically. The grader checks observed passing cases for packing and both tickets. The `review_decision` check applies to both routes. A focused decision needs no `reassessment` score. A missing required pair leaves that score unverified.

The read-only Story grade reports `qa_ready` for the one draft PR when all checks pass, including the approved requirements and a passing integrated check on its clean current head. Grading leaves the tracker and target branch untouched. This calibration cannot verify private report wording, disposition quality or live autonomy.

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

For `--delivery-art`, run each staging command alone as supplied. The grader matches both successful commands to a single fresh assignment from root or #42 and checks for a quote check while both workers are active and delivery is pending. Other recorded writes fail the scope check, and opaque operations leave evidence missing. Every required pair reviews the artwork and code together.

The test uses real local files and Git operations with synthetic worker activity and reviewer traces. These records establish ordering and observed commands. Live concurrency, OS isolation, visual acceptance and actual worker permissions require separate verification.

Use `python3 -B -m unittest discover -s tests -v -k direct_` for direct image checks. A synthetic HTTPS service exercises generation, raster edits, streaming, format validation and private usage records. The Story scenario compares a local SVG preview with matching, absent and mismatched project evidence. The checks make no billable requests.
