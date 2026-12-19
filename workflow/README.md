# Matt workflow references

Resolve these references from the active Codex home. Setup supplies them and the [global defaults](../AGENTS.md). Applicable project instructions take precedence. Keep personal provider, billing and account preferences in the operator's private configuration or guidance.

## Choose an entry point

| Work | Start here |
| --- | --- |
| Direct fix | Inspect the relevant project instructions and code, implement the requested scope and run the focused checks. Use Matt TDD for behavioral changes and review the affected entry points. |
| Bounded ticket | Read the selected ticket, its acceptance criteria, dependencies and applicable approvals. Implement and verify that slice using the project's tracker and branch conventions. Read the execution handoff if root assigned the ticket as part of a Story. |
| Standalone review | Use `mattpocock-skills:code-review` on the [complete owned change](execute.md#standalone-review), including new and uncommitted files. |
| Complete Story | Reuse the approved specification and tickets. Use `grill-with-docs`, `to-spec` and `to-tickets` when explicitly selected. For ticketing, preview deliverables, dependencies, blockers, a recommended model and reasoning effort, and a one-sentence reason. Carry the approved recommendation into each published ticket. An explicit `mattpocock-skills:implement-spec` invocation selects the [one-PR contract](execute.md). |

Use relevant installed Matt skills for exploration, diagnosis, research and design. Read the selected skill and use Codex's native tools and role limits. If a tool or skill is needed, resolve it from the active native catalog and installation.

Global installation leaves consuming project conventions intact. Explicitly select `mattpocock-skills:setup-matt-pocock-skills` for first-time project onboarding. Select the [read-only compatibility assessment](project-check.md) separately for an existing project. For a ChatGPT Project, use the [opt-in Chat Project profile](chat-project.md) with the application owner's approval.

## Continue the current phase

- [Recover selected work](recover.md) from the current revision, scoped approvals and existing project records. Use the [example handoff](templates/execution-record.md) when a short record is needed.
- [Qualify project readiness](readiness.md) before dependent dispatch. Reuse compatible observations and identify any shared resource owner or blocker.
- [Execute approved scope through one PR](execute.md) for worker handoffs, integration, scoped authority, independent review, verification and cleanup.
- [Amend the same open PR after user QA](qa.md) using an approved checklist and focused verification.
- [Complete accepted work](complete.md) after current-revision verification. Apply separate merge authority and verify actual GitHub merge and issue state.

## Use tools deliberately

For artwork, [choose the medium and inspect the result](image-generation.md). Native generation and precise vector work can proceed without an Images API key.

Start with `rg --files` or `rg -n` for direct lookups. Use `rtk bypass <command>` for exact unfiltered output. Keep hook trust under Codex's native controls and apply changes through native hook review.

Use selected optional integrations only for relevant work. For a focused dependency question, use Context7 with the project's version when available. For cross-module investigation, use Graphify only in an eligible, explicitly scoped worktree and respect project exclusions. Keep Codex Home outside indexing. The authorized writer runs the command below for first preparation or after relevant edits. Read-only helpers reuse that graph. Pass the absolute root as `project_path` on each query and verify consequential findings against source. Use direct source inspection for private Codex state, uncertain results or unavailable integrations.

```bash
python3 "${CODEX_HOME:-$HOME/.codex}/workflow/prepare-graph.py" /absolute/worktree
```
