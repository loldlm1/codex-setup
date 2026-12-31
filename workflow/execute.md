# Execute approved scope through one PR

Explicit `mattpocock-skills:implement-spec` selects Story execution through QA readiness. Follow the pinned Matt skills for the engineering method and consult their accompanying documentation for context. Projects define behavior, standards and acceptance. This contract governs Codex execution, grants, verification evidence and handoff.

## Start and record the selected work

Read the approved scope, tickets, dependencies and relevant comments. Reuse project instructions, tracker conventions, glossary, architectural decisions, test seams and acceptance criteria. Resolve missing material choices once. Preserve unrelated work. From the agreed base create or verify one integration branch. Record the initial base commit as the immutable review baseline before committing authorized planning documents or branching workers. On [resume](recover.md) retain that baseline.

Record Setup and Matt revisions in one concise [handoff](templates/execution-record.md) on the existing ticket or PR. Link evidence in place. Keep private inputs, full logs and credentials out of Git and public comments. Add separate artifacts only when requested, required by the selected method or project, or needed for diagnosis.

Treat the automatic compaction threshold as a ceiling. At ticket or phase boundaries, reduce context earlier by retaining decisions and evidence links. No forced restart is needed. Group independent checks and request focused output first. Inspect full evidence when risk, conflicts, failures or required verification call for it. Keep the full change and source evidence accessible for [review](#review-and-one-pr).

## Ownership and authorization

Explicit spec execution authorizes routine task commits, local integration merges, task branch pushes, issue progress and draft PR creation or updates in the selected repository within project restrictions. Pass the applicable grant source to workers. Preserve [global authorization limits](../AGENTS.md#authority-and-continuity).

Root controls grants, capacity, evidence verification and shared progress. For Stories, delegate hands-on work, including debugging and running project checks, to fresh workers. Return failures to the assigned owner. Root alone updates the tracker and PR.

If a binding rule, permission or capability prevents the method, hold the affected step. Record the conflict, resolver and required recheck. Continue independent work. Never substitute root or patch a skill.

## Delegate model and reasoning effort

At ticket preview, show scope, dependencies, blockers, a professional role grounded in the stack and main failure risk, an available model, reasoning effort and one sentence explaining the choices. Keep the approved recommendation on each ticket, including local ones. For older tickets or other assignments, record it in the handoff.

Choose capability and effort separately. Match model capability to the skills and consequences of error. Set effort for the ambiguity, interactions and uncertainty left by available checks. Use comparable outcomes, including defects, interventions and retries, to inform both. Only compare cost among options expected to meet quality requirements. Compare elapsed time and team cost per accepted result, including verification and retries. Use current official client guidance and applicable rates. Refresh stale comparisons and state unknowns.

Apply the same dispatch rules at every depth.

1. Recheck native availability for the role and remaining budget. Honor explicit operator pins independently. A model-only pin leaves effort open and vice versa. Defaults and approval of a recommendation leave choices with root.
2. Keep the original recommendation. Record the final requested pair, pins and the reason and evidence for any change before launch. Revise unpinned settings for availability, changed requirements or stronger evidence. If a pin cannot be honored or no qualified option fits the constraints, hold that assignment, record why and ask the operator. Continue independent ready work.
3. Pass the decision and pins in the handoff. Request `model` and `reasoning_effort` with `fork_turns="none"` or equivalent fresh CLI settings. Record each native effective setting when exposed and mark each unexposed setting unknown. Report any mismatch to root and reconcile it before edits or reliance on a required assessment.

Before escalating, have the owner diagnose the failure. Clarify missing criteria, obtain missing evidence or refer shared tool and access failures to root under [readiness](readiness.md). For a reasoning error, reconsider capability and effort under the same pins, quality bar and budget.

## Worker handoff and integration

Before starting any dependent assignment, root checks that each prerequisite, including external ones, is integrated and its required acceptance evidence passes regardless of issue state. Apply [readiness](readiness.md) and [capacity and phase rules](#helper-grants-and-review-phases). Continue independent ready work when blocked.

Give **every worker** absolute paths to the active Codex Home's `workflow/SOUL.md` and `workflow/IDENTITY.md` and require the [startup reads](../AGENTS.md) before work. Return loading gaps to root. Include the resolved execution reference and project instructions.

Use the [handoff](templates/execution-record.md) to point each worker to its scope, exclusions, approved criteria and public test seams. Include settings, launch context, owned paths, permissions, evidence, resources and helper grant (zero by default). Confirm base, assignment and settings before edits. Resolve conflicts with root.

Give each branch and worktree one writer at a time. Inspect before reuse and preserve unrelated work. For Story tickets, corrections and QA amendments, follow the isolated ticket procedure in `implement-spec` through synchronization with the integration tip. Require `mattpocock-skills:tdd` for behavior and [verification](#verification-ownership-and-cadence) on the synchronized result. Check prose and simple configuration directly. Extra checkpoint commits remain opt-in.

Root verifies the submission. Grant Matt’s fresh merger exclusive write access to the integration branch and worktree solely to merge that commit at the pinned tip. No product edits, tracker writes or target-branch merge. On drift or conflict, stop and return synchronization and checks to the implementer. Root verifies the resulting tip, reachability and affected acceptance before releasing dependencies or applying [cleanup](#clean-up-task-files). Record implementer worktrees as retained for Matt’s post-review cleanup step. Missing sign-off keeps files in place without invalidating acceptance.

### Handoff and deferral

When work pauses or changes hands, root updates the handoff with the working revision, any blocker and resolver, and one next action. Name retained paths and reasons. Verify the revision and necessary files remain accessible before [cleanup](#clean-up-task-files).

## Clean up task files

Apply this procedure to every task, goal and story at integration, merge, completion, handoff and deferral. In solo CLI work the same person signs as implementer and then performs the root checks before removing anything. At handoff or deferral, keep unintegrated changes and the minimum inputs and diagnostics needed for the recorded revision and next action.

1. The implementer identifies disposable outputs wherever the current task created them, including local state, temporary storage and worker checkouts. Leave historical data from earlier tasks outside this pass. Sign off on exact paths, naming the worktree itself if it can be retired. For a mixed directory, name just its disposable children. Identify what still needs a file and where required evidence will remain readable. If the original implementer is unavailable, a replacement implementer can inspect the current files and sign off.
2. Root alone performs the cleanup. Confirm the transition, then recheck each signed path's identity, contents and ownership against current workers, processes and downstream consumers. Open the required test, coverage or acceptance evidence at its retained location before deleting a copy. Keep unsigned paths, foreign work, shared inputs with live consumers and anything whose contents or use can no longer be confirmed. Operate on the named paths without following links into other locations.
3. For each proposed checkout, confirm its registered path and `HEAD` with `git worktree list --porcelain`. Check its history, files and private Git state from inside that checkout.

   - Verify `git merge-base --is-ancestor HEAD <retained-ref>` succeeds, using the accepted integration ref at ticket integration. Check the checkout's `HEAD` reflog, including earlier detached commits. Each commit it names must be reachable from a ref that will survive removal.
   - Inspect staged, unstaged, untracked and ignored files with `git status --porcelain=v1 --untracked-files=all --ignored`. Check `git ls-files -v` for assume-unchanged (lowercase) and skip-worktree (`S` or `s`) entries. Verify flagged paths against the index, accounting for expected sparse-checkout omissions. Keep the checkout if a path differs unexpectedly or its state is uncertain.
   - Check for paused Git operations, including merges, rebases, cherry-picks, reverts and bisects. Inspect the worktree's private Git directory (`git rev-parse --absolute-git-dir`) for operation state or other unaccounted-for data. List private refs with `git for-each-ref refs/worktree refs/bisect refs/rewritten`. Keep the checkout while an operation is in progress or a private ref, its target or other local state still needs preservation.

   Remove only signed-off disposable outputs, then recheck. Keep checkouts with local changes, unaccounted-for files, unique commits or current users. Retire an eligible clean checkout from a surviving worktree with `git worktree remove -- <path>` without force. Verify the path and registration are gone and the retained revision and evidence are still accessible.
4. Measure before and after removal. In the existing closeout, record the transition and revision, who signed off on which paths, what root actually removed, and what it kept or skipped and why. Count space attributable to this pass only. For example, report the decrease in allocated bytes across disjoint removed paths as an estimate of space recovered when a filesystem-wide free-space change cannot be attributed to this task. On retry, inspect what remains and count previously absent paths as zero.

## Helper grants and review phases

Use the smallest useful team. Before dispatch, read the selected workflow and [qualify the actual capabilities](readiness.md) in the intended roles. Honor its roles, sequence, required overlap, independence, continuation and outputs within the grant. If a role is unavailable, use only a permitted, verified equivalent that preserves these requirements and acceptance. Otherwise hold the dependent step, record the blocker, resolver and next action and continue independent ready work.

### Count capacity and check that work can finish

At startup and before each grant or dispatch, root applies the tightest host, project, operator, resource and phase limits, including per-session limits. Record usable capacity and its basis in the handoff. Distinguish configuration, native availability and observed overlap. Reuse compatible evidence or qualify needed overlap with a bounded authorized check. Count the participants, verify concurrent activity in fresh contexts and reconcile their release. Unknown headroom grants no extra dispatch.

1. Across sessions exclude only the coordinating root. Count each active or unresolved worker once, including mergers, waiting owners, descendants, reviewers, evidence operators and separate native roots. Add unused reservations only. Starting a worker in its reserved position replaces that reservation. Direct tool calls consume resources and budget without occupying worker slots.
2. Keep at most **three simultaneous implementers**, including reserved positions and specialist production writers. Count a separate native root by its assigned role. Check the proposed grant against both worker and implementer limits.
3. Before admitting work, trace how at least one owner can complete its assignment and release capacity **after** admission. Include waiting owners, all required concurrent roles and the order of resource leases. Count a future release only if its holder can finish or safely hand off without waiting on those same slots or resources. Queue any request that would close the last such path. Prioritize required checks over optional exploration.

For a required parallel pair, root reserves both positions together. The authorized owner launches both reviewers in parallel. Allow up to two concurrent pairs during implementation, exactly two independent reviewers each. Use fresh isolated contexts on the same pinned revision and complete range with the selected criteria. Keep reports separate and withhold peer findings until both return. The owner returns separate ticket assessments with the synthesis. Root owns cross-ticket and [final Story review](#review-and-one-pr). An incomplete pair blocks clearance. Final Story review allows zero implementers and only the two root-owned Standards and Spec reviewers after integration. Specialist assessments remain separate.

### Grant only the required work

Root records each grant's ticket, concurrent budget, exclusive owner, roles, required assessments versus optional work, pinned sources, permissions, outputs and resource allowances. Give each destination one writer. No workflow has a separate pool or automatic authority.

- **Read-only helpers and reviewers** inspect granted sources and return findings with source pointers. Allow only named disposable tests, probes, browser actions or evidence beyond inspection. Grant Matt’s optional explorer a shared notes destination outside the repository. No source edits, commits, merges or changes to trackers, canonical records, native state or accounts.
- **Generation-only workers** may write only named [artifacts in task staging](#delegate-a-collection-of-assets).
- **Production writers** require a separate root assignment as an implementer, with an [isolated branch, worktree and verification](#worker-handoff-and-integration). Only the specialist may edit those destinations during the assignment. A helper grant never conveys production rights.

Within its grant the implementer may dispatch fresh helpers or generation-only workers without further approval. Root dispatches its own research, cross-ticket assessments and final reviews. Apply the [worker handoff](#worker-handoff-and-integration) and [dispatch settings](#delegate-model-and-reasoning-effort) at every depth. Include the grant, exact source paths and revisions, full assessment range, required deliverables, recipients and completion or cancellation reporting. Start with `fork_turns="none"` or equivalent fresh context. Mergers, helpers, reviewers and generation-only workers cannot delegate or invoke another coordinator. These restrictions are procedural. Verify native enforcement separately.

Record identity and actual native parent, path and depth separately from logical ownership. A root-launched ticket helper remains that owner's alone. Each native root starts its own depth count. Continue the same worker only within its assignment as the method permits. Never lend workers or share ticket transcripts. Bring extensions, exclusive or contested access and recovery decisions to root.

The owner reports status, outputs, findings, pending checks and resource reconciliation to root. After verifying normal native completion, no descendants and permitted cleanup, the owner may use the same reserved helper slot for a fresh helper within the grant unless the workflow requires continuation. Root alone changes, transfers or releases reservations after reconciliation. For failure, cancellation or uncertainty, [recover before replacement](recover.md#recover-owners-and-allocations).

### Delegate a collection of assets

Apply the same fresh handoff and lifecycle to each generation-only worker. Grant a dedicated staging directory and exact output paths. The owning implementer alone imports selected outputs. New references, destinations or additional assets require a grant extension.

- **Dispatch.** Name one owner, intended surfaces and sizes, permitted references and revisions, shared style, variants, constraints, allowed tools and budget, individual output paths, checks and handoff destination. Give each path one writer.
- **While waiting.** Continue independent work. Wait at the first step that consumes the asset. A partial file or notification alone cannot unlock it.
- **Delivery.** Return selected paths and file identities, [inspection results and route](image-generation.md#inspect-before-handoff), costs or unknowns, pending items and resources to the owner. Confirm the writer has finished, verify the inputs, outputs and checks against the grant and inspect the imported files in context. Hold any missing, changed or failed item for [recovery](recover.md#recover-owners-and-allocations).
- **Review.** Include selected files and code together in the integrated range for both final reviewers. Keep supporting inputs and evidence through their last use and follow [task file cleanup](#clean-up-task-files).

### Allocation walkthroughs

These are simulated decisions. Report live native overlap separately.

| Scenario | Admission or recovery decision |
| --- | --- |
| An owner needs a production specialist and an independent reviewer alongside it. | With three slots, count two implementers and one read-only reviewer. The specialist alone edits the assigned component. The reviewer independently inspects a pinned snapshot while the writer remains available. Continue with the same writer for required revisions and recheck changed work. |
| A required specialist cannot access the target. | Qualify a substitute only if the workflow and project allow it. Without one, keep the assessment pending and advance unrelated work. |
| Three slots, two proposed owners each need a pair before finishing. | Start one owner. Queue the second. If an optional helper occupies a slot, let it finish independently and reconcile its release. Then reserve both remaining slots together and launch the pair. |
| An owner holds the only test device its reviewer needs. | Arrange and verify safe handoff before the owner waits. Order device access within the parallel review if permitted. If simultaneous device access is required, hold the pair until it is available. |
| Five slots, two waiting owners, a separate evidence root and one interrupted helper on a two-slot grant. | Four outstanding workers plus one unused reservation fill capacity. Preserve the helper and its outputs. If still running, return to that worker. Otherwise verify termination and cleanup before root reassigns its slot. The spare reservation belongs only to its grant. |

## Verification ownership and cadence

Use the project's actual runner and required checks, CI and coverage policy. Exercise security and integration changes at the affected boundary. Coordinate [resource access](readiness.md) before waiting. Verify a running service's source, process owner, ports and state. Isolate or serialize per project rules. Root records and resolves circular waits by safely releasing or reordering leases. Reassess blocked acceptance and ready work on native events without adding watchers.

- The implementer runs focused checks. For behavior changes, test a valid control and any reported failure. For shared or risky behavior, reference the approved criterion once in existing acceptance evidence. Trace affected readers, writers, transitions and history. Sample timing, retries and recovery by risk. Before review, link relevant paths, control and likely failure to results at the tested revision and flag unverified paths. Retain regression tests where practical. Review the complete ticket through final edits and obtain required assessments. Return base and result revisions, affected behavior, actual RED and GREEN for behavioral changes, required coverage measurements and any gaps.
- Root verifies the revision and source evidence directly. Assign integrated checks of affected callers, prior fixes and cross-ticket interactions to an authorized worker. Return incomplete work to the same owner. Require affected acceptance to pass before unlocking dependencies.
- Once all selected tickets are integrated, verify affected acceptance and run [whole-Story review](#review-and-one-pr). Use focused checks for corrections. Broaden checks when impact is uncertain, failures recur or the project requires it.
- After resolving findings and completing any required reassessment, require the full project suite and applicable gates to pass on the final integrated Story or amendment before QA. Compatible results for that exact revision count. If verification fails, resolve the failure, apply the correction procedure to any edits and verify the resulting candidate again.

Record the operation, tested revision, inputs, relevant environment and outcome once. For intermediate checks, reuse results across workers and sessions while behavior, source, inputs, tools, environment and resource state remain compatible. Repeat affected checks after material change, related failure or when live state or an approved plan requires it. Record the missing check and resolver for any required gap.

### Examples of acceptance checks

- Check the privacy rule for a legacy monetary target on display, during editing and when reopened from history. Verify an ordinary nonmonetary target still displays normally. Missing history evidence leaves that check open.
- Save A normally. Delay another save of A until B opens. B must stay unchanged and both the list and reopened A must show the edit. Repeat with a newer edit to A before the response arrives. The newer edit must survive in both views.

For workflow changes, walk through affected routing, recovery, [allocation](#allocation-walkthroughs) and review decisions, including mandatory pairs queued behind exploration and shared-resource waits. Distinguish walkthroughs from live enforcement. For approved live trials, verify native activity and commands against each grant, ancestry, pinned sources, freshness, actual access, findings and release. Preserve attempts, waits, costs, gaps and comparison-invalidating differences. Worker assertions alone cannot prove restrictions held.

## Standalone review

Keep small direct fixes local by default. Standalone Matt `implement` and `code-review` require the [independent pair](#helper-grants-and-review-phases). For `implement`, pin the session start before edits to include every session commit. Commit only owned work. Without commit authority, leave the index and history untouched and hold the commit step. Review alone grants no permission to edit, commit, push, publish reports, update a PR or close issues.

Follow `code-review` for the fixed point, source discovery, inspections and reporting. Pin both revisions. Limit its commands to owned changes when unrelated work is present. Use literal pathspecs. Include owned new files and inspect staged and unstaged changes separately if they cancel. For mixed files supply only owned hunks. Resolve uncertain ownership before sharing.

Keep the selected Matt skill’s verification and review sequence. Apply the [correction and reassessment procedure](#review-and-one-pr) within the grant. A review-only request stops at the separate reports and synthesis.

## Review and one PR

Open one draft integration PR after the first ticket merge. Reuse it through corrections and approved QA amendments. Keep accurate closing references only for fully covered original issues. Follow the tracker’s completion rules.

Apply [phase limits](#helper-grants-and-review-phases) to every round. Complete specialist checks outside the final pair. They cannot replace either reviewer.

1. Invoke Matt’s `code-review` on the [complete owned change](#standalone-review) from the original baseline through the same current revision, including owned uncommitted and new material. Give both reviewers direct access to source evidence and original scope. Withhold prior verdicts and peer findings. A skipped Spec assessment leaves clearance pending.
2. An incorrectly pinned, incomplete, interrupted or otherwise invalid pair cannot establish review completion. Preserve partial evidence and [reconcile workers](recover.md#recover-owners-and-allocations). Restore missing inputs and repeat the full pair on the current revision. Late reports or evidence cannot restore clearance. Never combine verdicts across rounds.
3. After both reports return, root links the separate originals in the [handoff](templates/execution-record.md). Track each finding by round, axis and position with its rule, impact, cause, disposition and evidence at the tested revision. Keep optional judgments separate from reproduced defects. Justify dismissals with evidence. Carry open findings through recovery, revision changes and later clean reports until root verifies resolution.

   For each behavioral finding, compare a counterexample with the approved rule and verify prior behavior at the relevant revisions. Record late discovery (a missed path already failed), recurrence (the same assumption failed after a verified fix), regression (a change broke working behavior) or unresolved product interpretation (link the decision needed). If unsure, record the gap and next check. File history alone proves none of these. Classification determines neither severity nor readiness.

4. For corrections, give one fresh implementer both complete reports, prior fixes, approved scope and the [worker handoff](#worker-handoff-and-integration). Require a disposition per finding, fixes across affected paths and regression checks for reported and neighboring cases. Count each failed assumption once across both reports and again only on recurrence.

   - On the second occurrence, explain what the earlier checks missed, reconsider the design or test assumption and broaden verification.
   - On the third, reassess the design. Root independently verifies the counterexample evidence before deciding on reassessment.
   - On further occurrences, revisit the abstraction, requirement or verification method.

5. Root verifies each disposition and its evidence, returning incomplete work to the same implementer. After integration, check affected behavior and prior fixes. Compare all changes since the last valid review with its scope and evidence. A correction requires a fresh pair in any of these cases.

   - It changes approved scope or acceptance criteria. Obtain approval before implementing the change.
   - It introduces a design decision outside the reviewed design.
   - It changes a reviewed interface, compatibility guarantee or shared behavioral contract.
   - It invalidates an assumption affecting other reviewed behavior.

   Also reassess when the project requires it or root cannot establish that the review still applies. Otherwise proceed to final verification without another pair. Record the reviewed and corrected revisions, decision and reason in the existing handoff. For reassessment, repeat this procedure from step 1 on the complete range from the original baseline. Evaluate any further corrections against the new assessment.

Keep or return the PR to draft while any required scope, criteria, assessment, finding or check remains unresolved. Record the blocker, resolver and next action there. Distinguish skipped optional checks from missing required evidence. Before completing Matt’s PR step, root confirms both assessments are complete, verifies every disposition and checks that any required reassessment and [final verification](#verification-ownership-and-cadence) are complete and successful. Include both reports within the grant. Link revisions, checks, environments and outcomes. Request user QA and apply [task file cleanup](#clean-up-task-files).

Use [qa.md](qa.md) for user QA and approved amendments and [complete.md](complete.md) for acceptance and merge verification. Final target-branch merge, release and deployment each require separate authority.
