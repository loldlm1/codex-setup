# Amend the same open PR after user QA

Use this phase after the original selected implementation is integrated, Matt's combined Standards/Spec review is complete, and all required project checks and acceptance evidence pass. An early draft PR does not start QA or prove readiness. Keep missing required evidence as a blocker under [execute.md](execute.md).

## Discuss and approve the amendment

Continue on the existing parent issue or PR. Use Matt's discussion approach to clarify the user's requested behavior, affected boundaries, and acceptance checks. Reuse settled decisions; do not automatically invoke another user-only discussion, specification, or ticket stage.

Propose a concise checklist on that same parent issue or PR. Identify the exact approved additions or corrections and their relevant checks, distinguishing any unapproved or deferred requests. Obtain the user's approval of that checklist before implementing its additional scope. Approval of an earlier round does not approve new requests in a later round. Small amendments use the checklist by default; do not automatically create child issues or a new specification/ticket hierarchy. Create a separate issue only when useful or explicitly requested, and keep its work separate unless approved for this run.

Link the checklist and its approval in the existing parent issue or PR. Preserve the original review baseline, approved scope and authorization. Before handing off or waiting for approval, put the current revision, any blocker and the exact next action on the same issue or PR. Keep unapproved and deferred requests outside the checklist. [Handoff and deferral procedure](execute.md#handoff-and-deferral)

## Implement and verify the approved checklist

Confirm that the existing PR is open. The coordinator gives a fresh Matt implementer the approved checklist, original baseline, current PR integration tip and the [same TDD handoff used for tickets and review fixes](execute.md#worker-handoff-and-integration). Select model and effort before dispatch. Apply and check the amendment on its assigned branch, then have the coordinator integrate it into the existing PR branch. Reuse approved public seams and validate documentation and simple configuration directly.

Routine task commits, local integration merges, pushes, and updates to the same PR use the existing scoped authorization. Checklist approval defines additional behavior; it does not grant final merge, release, or deployment authorization. Preserve unrelated work and do not open a second PR for an amendment to this open PR. If the PR has merged, use [complete.md's postmerge path](complete.md#handle-requests-after-merge) for a new branch/PR and proportionate approved plan. For a closed unmerged PR, reconcile the intended continuation through [recovery](recover.md) before implementing or creating a replacement.

Review the amendment and verify affected acceptance and project-required gates against the amended revision. Address findings and rerun the affected checks. Repeat the combined Standards/Spec review when changed scope or unresolved concerns justify it. Include the affected behavior, command and outcome, and link existing compatible results. [Verification ownership and cadence](execute.md#verification-ownership-and-cadence)

## Return the same PR for another QA round

Update the same PR with this round's integrated revision, approved checklist, review and check results. Return for user QA when the amendment and its required evidence are complete. If a required check remains outstanding, keep or return the PR to draft and put the blocker and next action in the PR.

Repeat discussion, checklist approval, Matt implementation, focused review/verification, and QA for each requested round. Keep the same original baseline, parent issue, PR, and relevant authorization throughout. Awaiting approval or QA is a persisted waiting state with a concrete next action; stop work without starting a background watcher or polling loop. On interruption, use [recover.md](recover.md) before mutations to reconcile the current QA round and actual PR state. User acceptance leads to [complete.md](complete.md) for the separately authorized final merge and completion checks; acceptance or readiness alone is not merged completion.

## Two-round example

This illustrative walkthrough uses one parent issue, one open PR, its existing branch, and the original baseline throughout. It does not describe a live QA result.

1. **Initial readiness:** the selected implementation, combined review, and required checks are complete. The coordinator records the evidence and requests user QA on the existing PR. An earlier in-progress draft was not QA ready.
2. **Round one:** the user requests a clearer empty-state message and suggests an export feature. Matt clarifies the message and proposes checklist A with its affected check. The user approves A; the export suggestion stays explicitly unapproved. A fresh Matt implementer applies only A and the coordinator integrates it on the same open PR branch. The coordinator records the scoped review and actual check results, updates the same PR, and persists `awaiting user QA` with the next action to obtain the user's response. No export work, new child issue, new PR, or watcher follows.
3. **Round two.** The user requests a correction to the approved message and defers a new settings panel. Matt proposes checklist B for the message correction. After the user approves B, the coordinator links the checklist and approval in the existing PR, keeping the original baseline and applicable authorization. A fresh Matt implementer applies B with the same handoff, and the coordinator reviews and integrates the checked result on the existing branch. The same PR returns for QA with current evidence.
4. **Wait or acceptance:** another QA request starts another approved checklist round. When the user accepts, record acceptance and the next final-merge action; the separate merge authorization and completion checks still apply.
