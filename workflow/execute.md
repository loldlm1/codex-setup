# Execute approved scope through one PR

This is the installed contract for an explicit `mattpocock-skills:implement-spec` invocation. It supplements that native coordinator without copying or editing upstream skills. User instructions and project restrictions take precedence. Follow the approved spec/tickets; do not restart a planning interview.

## Start and record the selected work

Read the selected spec, tickets, dependency relationships, and relevant comments. Reuse approved interfaces, testing seams, acceptance criteria, glossary terms, architecture decisions, and project tracker/domain/validation conventions. Identify missing material choices once; do not silently invoke Matt's user-only setup or planning stages. Keep small work proportional.

Inspect the working tree and preserve unrelated changes. Verify or create one integration branch for the selected scope from the agreed base. Capture the initial base commit once as the immutable review baseline. Commit authorized planning documents on that branch before branching workers. On an existing run, reconcile actual Git and PR state and retain the original baseline rather than replacing it with current HEAD.

Use the existing spec, tickets, PR and Git history for continuity. Add the immutable review baseline to the existing ticket or PR if it is missing. Link scope and approvals where needed. Put assignments, grants, check results and resource ownership in their existing handoffs or tracker discussions. When work pauses, root leaves the current revision, blocker and its resolver, and one next action in the existing ticket or PR. [Example handoff](templates/execution-record.md)

Default to zero new run reports or evidence files at any project size. Retain a separate artifact only for a project requirement or a concrete diagnostic need, and link it from the handoff or existing tracker. Keep private inputs, full logs and credentials out of public comments and Git.

## Ownership and authorization

The root coordinator follows Matt `implement-spec` for selected scope, dependencies, worktree workers, and the final combined Standards/Spec review. Root owns assignments, delegate grants, integration and issue/PR progress. Workers return the affected behavior, check and outcome in the handoff. Root performs integration itself, explicitly replacing the native skill's automatic merger delegation; do not create a separate merger agent. Native named agents describe responsibilities, not additional available Codex agent types or capacity.

Explicit spec execution authorizes routine task commits, local integration merges, task branch pushes, issue progress updates, and draft PR creation/updates in the selected repository, subject to project restrictions. Pass that authorization source to workers and preserve it across resumed work. Final target-branch merge, release, and deployment require separate authorization. Extra checkpoint commits remain opt-in.

## Delegate model and reasoning effort

The coordinator uses the operator's session settings or the applicable client defaults. Small changes can proceed directly. At Matt's ticket preview, show each deliverable's scope, dependencies, blockers, a provisional model and reasoning effort, and a one-sentence reason. Preserve the approved recommendation and reason on each ticket, including in a local tracker. For an older ticket without a recommendation or a general assignment, record the choice and reason in the handoff.

At dispatch, root checks the model and effort options the current native client can assign to that role. Preserve every explicit operator choice, including the budget. A model-only choice leaves effort to the coordinator. An effort-only choice leaves model to the coordinator. Approval of a coordinator recommendation leaves it coordinator-selected. A client or session default alone leaves a delegate setting unpinned. Keep project restrictions, resource grants and reviewer independence.

For coordinator-selected settings, weigh the task's ambiguity, consequences of failure and available verification against current official guidance and pricing for the applicable client and billing arrangement. Compare reliable outcomes on similar work and the total cost per accepted result, including verification and retries. Use observed completion, defects, interventions, elapsed time and total worker usage where available. Reuse evidence while the role, task class, client, available models and pricing remain comparable. Refresh it when relevant inputs change. When comparable results or cost data are missing, state what is unknown and choose using the strongest applicable evidence within the authorized budget.

Root may revise a coordinator-selected setting when it is unavailable or stronger evidence favors another available choice. Keep the original acceptance and all operator selections. Record the original recommendation, final pair, evidence and reason on the ticket **before** starting the delegate. Use the existing handoff for assignments without a ticket. If an operator-selected model or effort is unavailable, or no available pair fits the authorized budget and constraints, record the hold and ask the operator how to proceed. Hold only the affected work and continue independent ready work within existing grants.

At every depth, carry the recommendation, dispatch decision and operator-pinned settings into the fresh handoff. Pass the recorded `model` and `reasoning_effort` with `fork_turns="none"` or the corresponding fresh native CLI settings. If scope, risk or acceptance changes materially, record a revised recommendation and reason before dispatch.

Record the requested settings and each effective setting that native metadata exposes in the existing handoff. Mark individual unexposed settings as unknown. Report any observed mismatch and reconcile it with root before edits or reliance on a required review. On resumption, recover the original recommendation, operator selections and current dispatch decision before redispatch.

## Worker handoff and integration

Before dependent dispatch, root applies [project-aware readiness](readiness.md)
to the selected task and required planning/implementation/review roles. Reuse the
project's authoritative instructions or profile. Identify required capabilities,
quality policy, permitted probes and native routes, relevant runtime, plugin,
skill and config identities, startup and recovery rules, and shared resources. A catalog or configured
MCP name establishes no working access. Equivalent implementation roles require
the same qualified access, relevant identities and quality policy except an
explicit approved treatment; different projects/roles retain their own sets.

Root qualifies actual intended launch contexts using existing tools and bounded
checks, without a model call per probe/event. Declare resource concurrency,
identity/owner, lease lifetime, wait bound and positively owned cleanup; exercise
the selected multi-context seam when needed, including persistent MCP clients or
exclusive tools. Preserve independent review contexts and stricter root-only
operations. Readiness grants no OS isolation or native authority. A ready fact
does not reserve a resource: root still orders current leases before operations.

Use existing project and native facilities to qualify required capabilities.
Record status, grants, and any shared blocker, resolver and next action in the
existing handoff, ticket or PR. Block
only dependent dispatch. A shared failure goes to root once and independent
ready work may continue. Root resolves within existing
authorization, verifies recovery and invalidates affected facts/epochs before
reuse. Workers report the shared failure instead of separately diagnosing or
repairing it. Never silently change auth, trust, hooks, models, plugins or global
configuration, or substitute a fallback that weakens acceptance. For selected
trials, preserve failed attempts, waits, costs and comparison-invalidating
environmental mismatches.

Include the readiness requirements/qualification pointer, actual selected
launch/cwd and identity bounds, permitted operations, resource owner/lease/wait/
cleanup grant and root's one shared-failure resolver. Reuse valid facts rather
than broad rediscovery; missing or unexposed required facts remain explicit
blockers. Keep fresh-context loading, helper quotas, TDD and required independent
review/final acceptance unchanged.

Give every fresh-context implementation worker one selected ticket and its acceptance criteria, approved spec and decision pointers, assigned branch/worktree and ticket base commit, current integration branch/tip, original immutable scope baseline, relevant project instructions, this installed reference's resolved path, approved validation seams, resource/evidence ownership, and role-limited authorization. Use a self-contained handoff with the [dispatch settings](#delegate-model-and-reasoning-effort). Instruct the worker to report any observed mismatch and wait for root's decision before editing. Include the [effective limits and outstanding allocations](#helper-grants-and-review-phases), root's concurrent helper budget (explicitly zero when ungranted), permitted roles, bounded sources/revisions, permissions/output locations and resource allowances. Preserve one accountable writer per assigned branch. Include this explicit instruction in every implementation or review-fix worker handoff:

> Use `mattpocock-skills:tdd` at the approved public seam. Run one failing behavior test, confirm the intended RED, make the smallest implementation that satisfies it, and observe GREEN before the next slice. Derive expected results independently. Refactor at Matt's code-review stage and rerun affected checks. For documentation or simple configuration, validate the actual contract directly. Return the behavior, command, outcome and any required gap in the handoff. Additional checkpoint commits remain opt-in.

Resolve the active Codex home (`$CODEX_HOME`, otherwise `$HOME/.codex`) and include absolute pointers to its `workflow/SOUL.md` and `workflow/IDENTITY.md` in every worker handoff. Explicitly require fresh-context workers to read both before starting. Inherited-context workers must verify that the actual contents from those active files are loaded; if that cannot be verified, read both. A filename, a summary, or an echoed handoff is not proof of loading. Report missing or unreadable files accurately and return any loading gap to the coordinator. Resolve these references independently of the project/worktree directory and plugin caches. Coordinators follow the same reading rule at session start.

Use the installed Matt debugging and review skills when relevant, alongside project-specific checks. Resolve the real project test runner. Directly inspect documentation/configuration contracts instead of manufacturing prose assertions. Do not add a framework, CI, hooks, or a watcher merely to coordinate the workflow.

Start each ticket in an isolated worktree/branch based on the current integration tip. Inspect any existing worktree and preserve work; do not blindly reset an unrelated or dirty branch. Before reporting ready, merge the current integration tip into the worker branch, resolve conflicts, and apply the [verification cadence](#verification-ownership-and-cadence) to the integrated change. Return the ticket base and result revisions, the affected behavior, the check and its outcome, and any required gaps. Root verifies the submitted revision and evidence, integrates the result and checks changes made by integration. Integrate accepted results promptly rather than waiting for a whole batch.

A prerequisite is available only when its work is integrated and its required acceptance evidence passes, even if its issue remains open. Check both conditions before starting dependent work. Verify out-of-scope prerequisites the same way. Missing required operational evidence is a blocker; local tests alone cannot substitute for it.

Collect the implementer's cleanup sign-off with the ticket handoff. Once root has verified that the exact submitted commit is reachable from the integration ref and the affected acceptance checks passed, perform [task file cleanup](#clean-up-task-files). A missing sign-off leaves the files in place and the accepted integration stands.

### Handoff and deferral

When work changes owners or is deferred, root puts the working revision, any blocker and one next action in the existing ticket or PR. Name each retained path and why it is needed in the closeout. Keep the smallest set of inputs and evidence that lets the next owner resume, along with unintegrated work and files with live consumers. For example, keep the failure trace needed for diagnosis and release the rebuildable compiler output beside it. Root verifies that the revision and retained files are accessible, then follows [task file cleanup](#clean-up-task-files) using the implementer's exact-path sign-off. If the original implementer is unavailable, the replacement inspects the current paths before signing.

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

Choose the smallest team that can advance independent work or meet a required review. Work directly when coordination adds more than it saves. At startup and before each grant or dispatch, root checks the tightest applicable host, project, operator, resource and phase limits. Respect each session's native limits as well as shared constraints. An exclusive resource can block a particular assignment while unrelated work continues. Direct tool calls consume tool capacity and budget without occupying worker slots.

Record the usable capacity and its basis in the existing handoff. Distinguish configuration, native availability and observed overlap. A higher configured value alone proves no concurrency. Reuse compatible native evidence or qualify the needed overlap with a bounded authorized check. Count its participants, record native ancestry, fresh contexts and overlapping activity, and reconcile completion and resources. Unknown headroom grants no extra dispatch.

Across all sessions, exclude only the coordinating root. Count each active or unresolved worker once, including waiting owners, descendants, reviewers, evidence operators and separate native roots. A separate root has its own depth origin and counts by its assigned role. Add only **unused** granted slots. Filling a reserved position replaces that reservation in the count. Keep the sum within effective capacity and at most three simultaneous implementers, including any reserved implementation positions.

Root grants each ticket a bounded concurrent budget, roles, source pins and permissions, including any [staged artwork](#delegate-a-collection-of-assets). An implementer can request assistance for a specialized workflow and use fresh delegates within its grant without another user confirmation or per-child root approval. Return extensions, new roles or sources, exclusive or contested resources and recovery decisions to root. Root alone reduces, transfers or releases reservations. A spare slot alone grants no purpose or authority.

Ticket helpers belong exclusively to one implementer and normally are that implementer's native children at depth2 from root. Root directly spawns its own research, cross-ticket assessments and final reviews within the same capacity. Record logical owner separately from native parent/path/depth: a root-spawned delegate is depth1 even when assigned a ticket owner. Another implementer may not assign, redirect, borrow or share an owner's helper or transcript. Root may resolve blockers and manage lifecycle; transferring useful findings does not transfer ownership. Unrelated work requires a new grant and fresh context after the old allocation is reconciled.

| Phase | Active implementers | Helpers/reviewers | Admission rule |
| --- | --- | --- | --- |
| Normal implementation | At most three | Flexible exclusive per-ticket budgets and root delegates | Workers and unused reservations fit effective capacity. Uneven allocations are allowed. |
| Selected independent pairs | Owners remain counted | Exactly two independent reviewers per selected assessment; up to two concurrent pairs | Root reserves both positions of each pair. A pair has no third reviewer. |
| Final Matt Standards/Spec review | Zero | At most two root-owned independent review delegates | All selected implementation is integrated before the required pair starts |

The pair rule applies when the selected method requires two independent parallel assessments. Admit only the pairs that fit actual capacity, reservations and project resources; postpone other dispatch or await released positions when needed. Do not weaken a required pair into serial or partial review. Both reviewers receive the same owner's pinned source revision and complete review range, selected native criteria and independent fresh contexts. The owner withholds each reviewer's findings from its peer until both return, then synthesizes and preserves the separate assessments. Root owns cross-ticket and final synthesis. If a pair cannot be admitted or completed, its gate stays pending. Other explicitly granted independent work can use remaining capacity without adding a third reviewer to a pair.

A request identifies the owner/ticket, concurrent budget, permitted roles, optional exploration versus required independent review, bounded sources/revisions, output destination and any evidence/resource allowance. Root records its grant and reservation. The implementer keeps concise ticket-owned evidence for each helper's identity, logical owner, actual native parent/path/depth, `fork_turns="none"`, role/purpose, source pin, authority/output, status, findings and release/recovery; it reports pointers to root for the shared record. Only root increases, reassigns or releases global allocations. While queued, continue authorized independent work or optional exploration inline. Missing mandatory review remains a gate.

Every helper/reviewer uses `fork_turns="none"` and a self-contained bounded prompt. Use this handoff checklist; a budget is not permission to inherit the owner's transcript:

- Active Codex-home SOUL/IDENTITY absolute paths and actual loading requirement; applicable project instructions and resolved execution reference.
- Root grant pointer, exclusive owner/ticket, granted role/purpose and whether the review is required. Include the selected model, effort and reason under the [dispatch policy](#delegate-model-and-reasoning-effort).
- Exact permitted source paths, pinned revision and full review range; no other ticket history or peer findings.
- Inspection/findings authority only; no source edits, commits, merges, tracker/canonical/native/account mutations or descendants.
- Expected findings/source pointers, owner and output destination; named bounded disposable evidence/test/probe/browser allowance and resource ownership if explicitly granted, otherwise none.
- Completion/cancellation reporting to the owner; owner reports native status, partial findings, outstanding acceptance and resource reconciliation to root.

Do not pass implementer mutation authority to a delegate. Delegates return findings; authorized writers persist necessary notes. A named bounded evidence allowance grants only its stated actions/artifacts and does not authorize source changes or descendants. Respect stricter project root-only operations and resource restrictions. Freshness and depth are independent; in Codex0.169 V2, `max_depth` is V1-only and ignored. The no-helper-descendants rule, exclusive ownership and read-only authority are procedural controls, not native depth enforcement or OS/tool sandbox isolation. Verify installed backend behavior before making stronger claims.

The implementer manages its helpers' work and reports completion, failure or cancellation. A normally completed helper can be replaced within the same still-reserved budget after the owner verifies native completion, no descendants and permitted resource/output cleanup and reports evidence to root; this does not release or transfer the global reservation or widen its grant. Failures, cancellation, uncertain liveness and contested resources require root's recovery decision before replacement. Root reconciles that evidence before releasing or reassigning global capacity. A cancellation request, stale row, absent reply or unloaded native context does not prove release. Preserve partial findings and pending required review; use [recover.md](recover.md) when liveness or ownership is uncertain. Root can release a reconciled allocation and grant a fresh helper to another owner; it cannot turn a continuing helper into a shared one.

Focused research and review skills use the same budgets and permissions, with no extra pool or recursive fan-out. For native implement-spec exploration and Matt research, keep authorship with the assigned writer: delegates return findings and authorized writers create notes. A skill's subagent request must fit a concrete existing root grant. Preserve selected independent parallel review methods. Helpers/reviewers cannot invoke another coordinator or spawn descendants; do not copy or edit plugin caches.

### Delegate a collection of assets

A **generation-only worker** uses one worker slot and may write only the named artifacts in a dedicated task staging directory. Keep helpers and reviewers read-only. Count anyone editing production files as an implementer, with a separate assignment and exclusive destinations. The owning implementer alone imports selected outputs into its ticket. Root integrates the ticket.

Use the same fresh context, owner, dispatch settings, source pins, lifecycle and no-descendants rules as for helpers. Replace the findings-only permission with the exact staging grant. A specialized workflow can use an existing grant directly. Return any extension to root before acting. For example, permission to deliver two illustrations leaves a third poster, a different destination or a new reference outside the grant.

- **Dispatch.** Name one owner, intended surfaces and sizes, permitted references and revisions, shared style, variants, constraints, allowed tools and budget, individual output paths, checks and handoff destination. Give each path one writer.
- **While waiting.** Continue independent work. Wait at the first step that consumes the asset. A partial file or notification alone cannot unlock it.
- **Delivery.** Return selected paths and file identities, [inspection results and route](image-generation.md#inspect-before-handoff), costs or unknowns, pending items and resources to the owner. Confirm the writer has finished, verify the inputs, outputs and checks against the grant and inspect the imported files in context. Hold any missing, changed or failed item for [recovery](recover.md#recover-owners-and-allocations).
- **Review.** Include selected files and code together in the integrated range for both final reviewers. Keep supporting inputs and evidence through their last use and follow [task file cleanup](#clean-up-task-files).

### Allocation walkthroughs

These simulated decisions exercise the contract. Report live native overlap separately.

| Scenario | Admission or recovery decision |
| --- | --- |
| One small documentation correction | Root edits and checks directly. A tool call uses zero worker slots. |
| Host allows three workers. Two owners are active and one needs a review pair. | Queue both reviewers until two slots are available together. Keep the required review pending. |
| Host and operator allow eight, project allows four | Two owners and two helpers fit. Reject a fifth worker even in a separate session. |
| Configuration allows eight, actual headroom unknown | Continue existing authorized work. Verify capacity before adding workers. |
| Seven slots verified and permitted, three independent implementations | Two owners each need an independent pair on their pinned changes. Three owners plus four reviewers fit. A fourth implementer remains disallowed. |
| Five slots, two waiting owners, one separate evidence root, one helper running against a two-slot grant | Four workers plus one unused reservation fill capacity. Only the granted second helper can start. Cancellation of the first leaves its slot occupied until reconciled. |
| A workflow needs another owner's helper or an exclusive tool | Return to root. Preserve the helper's owner and transcript. Order resource leases or request a new fresh helper within capacity. |
| Requested effort unavailable | Preserve an operator pin and ask how to proceed. For a coordinator choice, record the available alternative and reason before dispatch. Retain the original recommendation and mark any unobserved effective setting unknown. Continue unaffected work. |
| Final whole-spec review | After integration and release of implementers, reserve both slots for Standards and Spec on the same baseline and head in independent contexts. |

## Verification ownership and cadence

Choose checks that establish the affected acceptance criteria. Honor the project's required checks, CI gates and coverage policy. Verify documentation and simple configuration against the actual contract. Exercise meaningful security and integration changes at the boundary they affect. Finish when the applicable checks and required reviews pass.

Coordinate helper/reviewer grants with shared verification access before waiting. Identify the source revision under test, service/process owner, ports, mutable state, permitted operations, and evidence owner/location. Use existing resource isolation when supported; otherwise follow the project's serialization or lock convention. Do not accept a convenient running server without evidence that its process and state belong to the source under review. Project restrictions on native operations, tests, probes, and browser actions remain binding.

Root orders resource access and delegate grants to avoid cycles between resource holders and owners awaiting findings. If a delegate needs a resource held by its waiting owner, release or reorder the contested allocation safely within project conventions and record the wait/resolver before proceeding. Reassess grants and ready work after completion, failure, accepted integration, blocker changes, or resource release; prioritize blocked acceptance and dependency unlocking when they limit progress. Use native activity/notifications, not a watcher or polling service.

- The implementer runs the focused check and reviews the complete ticket range, including earlier commits and final edits. Return the base and result revisions, affected behavior, command and outcome in the handoff. Include actual RED and GREEN for TDD, measured coverage when required, and any outstanding required check.
- Root reviews the submitted result and checks the compatibility of its evidence with the integrated revision. Verify affected acceptance before unlocking dependent work. Reuse applicable worker checks and repeat those affected by integration.
- After all selected work is integrated, root verifies that the required gates cover the current result and runs the independent Matt Standards/Spec review against the original baseline and current integrated revision.

Record a live operation, the tested revision and inputs, relevant environment identity, and observed outcome once in the existing handoff, ticket or PR. Workers and later sessions link or reuse that result when it still covers the changed behavior and the relevant source, inputs, tools, environment and resource state remain compatible. Repeat the affected check after a material change, a related failure, a live-state requirement or an approved plan requirement. Name the required check and resolver when evidence is missing.

### Examples of acceptance checks

These are walkthroughs for consuming projects. Apply their existing project and CI gates in both cases.

- **Report parser.** Pass a saved test report to the public parser. For a report with seven passes and two failures, expect nine tests in total. This check is sufficient when only the total calculation changed.
- **Test launcher.** If the launcher changes, invoke the supported wrapper on the intended host. Observe it start the intended test runner with the selected configuration. Record the operation, tested revision, host, runner and result in the existing ticket or PR. Reuse the result until the launcher or relevant environment changes, a related failure occurs or acceptance requires a fresh run.

Validate the contract directly with the allocation walkthroughs above, plus mandatory review queued behind optional exploration and shared-resource wait ordering. For routing changes, walk through selections and mismatch decisions at the handoff. Check selected native review methods against phase rules without inventing UI work. Walkthroughs establish procedural compatibility, not runtime enforcement. For an approved live trial, capture useful owned helpers' root budget, identity/owner/native ancestry, source pins, fresh handoffs, observed activity, returned findings and reconciled release. Inspect scoped native activity/command evidence for read-only/no-descendant observations; worker assertions alone are insufficient. Keep raw private logs outside Git and record required evidence gaps explicitly.

## Standalone review

For a bounded ticket, pin the starting revision before edits. When authorized, follow Matt’s `implement` order and commit only owned work before review. Commit fixes separately within that grant. Without commit authority, leave the index and history untouched and review the working changes directly. A review request alone grants no permission to edit, commit, push, publish reports, update a PR or close issues.

For `code-review`, resolve the requested fixed point and HEAD to commits. Establish the exact owned paths and changes from the request and starting state. For wholly owned paths use these commands from the repository root, replacing the placeholders with the pinned revisions and individually quoted paths.

```text
git --literal-pathspecs log <base>..<head> --oneline -- <paths>
git --literal-pathspecs diff --merge-base <base> -- <paths>
git --literal-pathspecs ls-files --others --exclude-standard -- <paths>
```

Include the actual contents of owned new files. Check staged and unstaged diffs separately if changes cancel out. An empty commit list or tracked diff alone cannot establish that the review is empty. Exclude unrelated edits, including within shared files. Supply only the owned hunks there and resolve uncertain ownership before sharing.

Give both [independent reviewers](#helper-grants-and-review-phases) the same pinned scope, commit list, scoped commands and owned changes, including new files. Keep the native Standards and Spec criteria and reports separate. If the inputs change during review, refresh the scope and repeat the affected assessment with both reviewers. For an integrated Story, retain the full range below.

## Review and one PR

Maintain one integration PR for the selected scope; resume it when it remains open. A draft may open after the first ticket integration. Use accurate original issue references; include closing references only for work this PR will fully complete, and do not promise closure of a partially implemented parent spec. Keep issues open until their expected completion event unless the project's tracker conventions require otherwise.

After all selected tickets are integrated, root admits Matt's final independent Standards/Spec pair with zero active implementers and at most two inspection/review delegates, using the phase and independence rules above. Give both fresh reviewers the same immutable starting revision and integrated head. The Standards axis checks project conventions and engineering quality. The Spec axis checks approved behavior and exclusions. Preserve both axes and the native review criteria. Required additional security analysis reuses or awaits release of those allocations. Give the combined findings to one fresh Matt implementer using the same TDD handoff and integration PR. Refactor during review, rerun affected checks and review the changed result. Broaden review when changed scope or unresolved concerns justify it. Preserve required parallel assessment.

Record actual checks, environments, and outcomes; distinguish optional unperformed checks from required missing evidence. Override any native unconditional ready step: missing required verification keeps the PR in draft. An in-progress draft is not ready for user QA. Request QA only after the original selected implementation, combined review, and required checks are complete. Publication and ready-for-review are intermediate milestones; neither proves an authorized final merge or issue closure.

At handoff, link the integrated revisions, reviews and required check outcomes in the same PR. For a human wait, put the working revision, blocker and next action in the existing ticket or PR. Apply [task file cleanup](#clean-up-task-files) to proposed worktree removals.

Continue original user QA and approved amendments under [qa.md](qa.md). For acceptance, separate final-merge authorization, current-revision requirements, and actual merge/issue verification, use [complete.md](complete.md). Do not report readiness as merged completion.
