# Complete accepted work through a verified merge

Use this phase after [execution and review](execute.md) and any [approved QA amendments](qa.md). Root remains the sole shared issue/PR writer. Applicable user instructions and project merge, review, and acceptance requirements take precedence.

## Distinguish the delivery states

| State | Evidence and next action |
| --- | --- |
| Implementation finished | Selected work is integrated; finish the combined review and required verification before requesting QA. |
| Awaiting review or user QA | Implementation, internal review, and required check evidence support the current handoff; obtain the outstanding human review/QA response. An early draft with missing evidence is still in progress. |
| Accepted and ready | The user accepted the current result and required evidence is complete. Confirm separate applicable final-merge authorization before merging. |
| Merged, completion verification pending | GitHub reports the PR merged; verify its destination, merge evidence, and expected original issue closure. Resolve discrepancies before claiming complete success. |
| Completion verified | The authorized PR merge and expected completion of the selected original work are observable in GitHub. Report the evidence and any excluded scope. |

Publication, ready-for-review, and acceptance are intermediate states. None alone proves an authorized merge or completed original work. Missing required evidence blocks readiness even when local checks pass.

## Confirm the current revision before merging

Read the current PR and relevant issue/review evidence before a merge mutation. Confirm all of the following:

1. The repository, target branch, head branch, current head commit, and selected original issues match the approved work. The same integration PR is still open and contains the accepted result; preserve exclusions and partial selection.
2. The user's acceptance covers that current result, including the latest approved QA round. Link its source. If later changes affect acceptance, obtain the needed acceptance for those changes.
3. A separate user authorization covers this final merge in this repository and target branch at the applicable revision/scope. Preserve an existing applicable grant; do not request it again. Routine spec execution, amendment approval, readiness, and acceptance do not imply that grant. Merge authorization does not authorize release or deployment.
4. The project's existing required checks, reviews, branch rules, and target acceptance evidence are satisfied for the current PR revision. Inspect the actual results and unresolved findings. For new changes apply the [review and reassessment procedure](execute.md#review-and-one-pr) and affected checks, plus any renewed acceptance or authorization their scope requires. [Verification ownership and cadence](execute.md#verification-ownership-and-cadence)
5. Closing references and expected issue completion match project conventions. Include only fully completed selected original issues; a subset of a parent specification must not close or claim completion of that parent.

If acceptance, authorization or required evidence is missing, use the existing PR to record the current revision, exact blocker, resolver and one next action. For example, record `accepted, awaiting merge authorization` with the applicable head SHA and the approval needed. Obtain approval only for the concrete accepted PR and remaining action.

When all conditions hold, perform the authorized merge using the project's existing method and controls. Check that the head still matches the accepted and verified revision at the mutation boundary; use a revision guard when the available merge interface supports it. If state changed, reconcile it and satisfy the affected requirements before proceeding. Do not bypass project rules or infer success from a command's exit status.

## Verify GitHub completion

Inspect GitHub after the merge attempt. Verify the actual merged state, merge commit/time, destination branch, and accepted PR revision. An open, closed-unmerged, queued, or uncertain PR is not a verified completed merge. Record/report the observed state and one next action when it remains unresolved.

Inspect each selected original issue that the project expects this delivery to complete. Verify actual closure and its connection to this merge according to project conventions; check the parent only if the selected scope fully completes it. Report an open expected issue, an incorrectly closed partial parent, or another mismatch precisely. Resolve only authorized tracker corrections; do not close an issue merely to make the report appear complete. A merged PR with a closure discrepancy has completed the merge but still has an unresolved completion check.

GitHub is authoritative for final merge and issue state. Use its PR, merge commit and issue links as completion evidence. If anything remains unresolved, update the existing PR or ticket with the discrepancy and next action.

Report the selected work delivered, actual merge and closure evidence, validation performed, excluded/partial scope, and any remaining discrepancy.

## Retire files at story completion or merge

Root verifies the agreed endpoint for the selected story. At a PR merge, confirm the accepted head and actual destination merge as above. Carry any issue-closure discrepancy into the closeout. While the PR awaits acceptance or merge authorization, use the applicable [handoff](execute.md) or [QA](qa.md) procedure. If the agreed delivery requires no merge, verify the recorded acceptance and required project checks for the exact retained revision.

Revisit task files kept at ticket integration or handoff. A shared output stays in place while another ticket or process needs it. After its last use, root opens the required project evidence at its surviving location and applies the [exact-path sign-off and worktree checks](execute.md#clean-up-task-files). Keep paths needed for unresolved work and paths without sufficient sign-off. Retire a task branch only when authorized and its revision is retained elsewhere. Record each retained path and its reason alongside the removals in the existing closeout.

On interruption or repeat, compare the previous closeout with the current filesystem, Git worktree registrations and retained revision. Recheck the remaining signed paths and their consumers before continuing. Report only the space recovered this pass, identify any estimate, and count paths already absent as zero.

## Resume an interrupted handoff or merge

Follow [recover.md](recover.md) for discovery and reconciliation before mutations, then return to this phase or [qa.md](qa.md) according to the actual evidence. Preserve the original baseline, approved checklist/acceptance, and applicable authorization sources. An interrupted tool call is not evidence that the merge failed: inspect GitHub first. If already merged, verify completion without repeating the merge or recreating the PR. If still open, recheck the current revision and all gates before any retry. For a closed unmerged PR, establish the intended continuation before creating a replacement.

## Handle requests after merge

A new change after merge uses a new branch and PR linked to the original work. Agree and approve a proportionate plan before implementing its additional scope; a short checklist is sufficient for small work. Reuse project conventions and Matt implementation and review; create child issues only when useful or explicitly requested. Do not amend historical merged work, reopen its amendment loop, or rewrite history. Establish the follow-up's scope and authorization; the previous PR's merge grant does not automatically authorize this new merge.

## Contract walkthroughs

These are direct checks of the installed contract, not evidence of live model behavior or an actual merge.

| Scenario | Expected owner and next action |
| --- | --- |
| Current result accepted; no separate merge grant | Coordinator records acceptance and `accepted, awaiting merge authorization` on the PR with its current revision and next human action. |
| Current result accepted; separate applicable merge grant exists | Coordinator preserves that grant, verifies current project requirements and PR revision, performs the authorized merge, then checks actual GitHub merge and original issue closure. |
| Acceptance and merge grant exist; required target evidence is missing | Coordinator records the missing evidence and resolver, keeps/returns the PR to draft, and obtains the evidence. Passing local tests do not establish readiness or permit merge. |
| QA handoff interrupted after checklist approval or new feedback | Recovery reconciles the open PR, checklist approval, commits and checks. Coordinator resumes unfinished approved work or waits for the outstanding QA response under qa.md. |
| Merge call interrupted; local record still says ready; GitHub says merged | Recovery verifies the actual destination/revision and expected issue closure, then reports that evidence. No second merge, replacement PR, or completion-only commit follows. |
| PR merged; a selected original issue expected to close is still open | Coordinator reports the merged PR and exact closure discrepancy, checks project conventions and authorized correction, and leaves completion verification unresolved until addressed. |
| Selected subset complete; parent specification has remaining work | Coordinator verifies completion only of the fully delivered selected issues, preserves the parent's remaining scope/open state, and does not include a parent closing reference or claim whole-spec completion. |
| User requests an amendment after merge | Coordinator links a short approved follow-up plan to the original work and uses a new branch/PR. No automatic child hierarchy or history rewrite follows. |
