# Example handoff for an existing ticket or PR

Use the details needed to resume the work. Link scope, approvals and prior checks where they already appear in the spec, tracker, PR or Git history. Workers give the behavior, command and outcome in their handoff. The coordinator updates the existing ticket or PR when others need the information.

- Current revision, branch or PR, and accountable owner.
- Links to the approved scope, material decisions, scoped grants and immutable review baseline where applicable.
- For delegated work, the applicable limits and supporting observations, outstanding assignments and unused reservations across sessions, and any pending cancellation or exclusive lease. Link the staffing reason, operator pins, requested settings and observable settings or unknowns.
- Affected behavior, completed checks and outcomes, and outstanding checks. For a live check, include the operation, inputs and relevant environment identity.
- Blocker and its resolver when work is waiting.
- One next action.

For example, the parser fix is integrated at `<sha>` and its saved-report check passed. The launcher changes at `<other-sha>` still need a wrapper launch on the intended test host. The maintainer is restoring access. Next, run the wrapper at `<other-sha>` when access returns and add the observed result to this ticket. The existing PR links both changes and their original baseline.

Retain a separate artifact only for a project requirement or concrete diagnostic need. [Execution](../execute.md#start-and-record-the-selected-work) and [recovery](../recover.md)
