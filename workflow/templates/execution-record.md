# Example handoff for an existing ticket or PR

Update one short record. Omit inapplicable fields and link existing evidence.

- **Scope** — Approved ticket, exclusions, decisions, acceptance criteria and grant sources.
- **Owner** — Phase, responsible worker, branch/worktree, original review baseline, ticket base, submitted revision and integration tip or PR.
- **Dispatch** — [Staffing decision](../execute.md#delegate-model-and-reasoning-effort), pins, requested and effective settings, [capacity and grants](../execute.md#helper-grants-and-review-phases), outstanding assignments, unused reservations, leases and [readiness](../readiness.md).
- **Evidence** — Affected behavior, [checks and outcomes](../execute.md#verification-ownership-and-cadence), required assessments, remaining gaps and [retained paths](../execute.md#handoff-and-deferral).
- **[Review](../execute.md#review-and-one-pr)** — Separate reports, open findings and links to verified dispositions and checks by round. Record the reassessment decision and reason for the reviewed and corrected revisions. Count rounds separately for each approved [QA amendment](../qa.md).
- **Next** — Blocker, resolver and one action.

Example review update. R1 regression from `<base>`. Applying saves in arrival order overwrote newer edits ([rule](../execute.md#examples-of-acceptance-checks)). Standards 1 fixed and Spec 1 fixed at `<sha>` (`<checks>`), one occurrence. Reassess from `<base>` through `<sha>` because the fix moves retry ownership. R2 Spec 1 blocks QA. Retries restored arrival ordering at `<tip>` (`<replay>`). The owner will test reordered retries for this recurrence.
