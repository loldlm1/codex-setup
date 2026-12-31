# Matt workflow references

Keep provider, billing, account and context settings private to the operator's Codex Home.

## Choose an entry point

| Work | Start here |
| --- | --- |
| Direct fix or bounded ticket | Check scope, dependencies and approvals. Implement and verify the slice under project conventions. Review in the current session unless the project or user requires independent review. |
| Standalone Matt `implement` or `code-review` | Use the [independent Standards and Spec pair](execute.md#standalone-review) on the complete owned change. |
| Story planning | Invoke `grill-with-docs`, `to-spec` and `to-tickets` only when explicitly selected. Include the [staffing recommendation](execute.md#delegate-model-and-reasoning-effort) at ticket preview and publication. |
| Approved Story | Explicit `mattpocock-skills:implement-spec` selects the [one-PR contract](execute.md) through QA readiness. Assigned workers follow their [ticket handoff](execute.md#worker-handoff-and-integration). |

Read the relevant installed Matt skills, including for exploration, diagnosis, research and design. Respect native tool and role limits. First-time onboarding via `mattpocock-skills:setup-matt-pocock-skills` and the [existing-project compatibility assessment](project-check.md) each require separate selection.

## Size a new Story

Before approval, propose separate Stories for outcomes that can ship and be accepted independently. Name dependencies and where each shared criterion is checked. Explain what must stay together. The operator chooses scope before Matt’s vertical ticket planning. Keep one integration PR per approved Story. Leave active Stories, approvals and baselines intact.

For example, keep capture and recovery together if a new save format would otherwise make records unreadable. Check saved values after recovery. Historical reporting can ship later and must show those same values.

## Continue the current phase

- [Recover work](recover.md) from the current revision and [handoff](templates/execution-record.md).
- [Qualify required capabilities](readiness.md) before dispatch and [verify integrations](execute.md#verification-ownership-and-cadence).
- [Amend the same open PR](qa.md) after user QA.
- [Complete accepted work](complete.md) under separate merge authority and verify GitHub merge and issue state.

## Use tools deliberately

For artwork, [choose the medium and inspect the result](image-generation.md). Native generation and precise vector work can proceed without an Images API key.

Start with `rg --files` or `rg -n` for direct lookups. Use the reviewed RTK hook for ordinary supported commands and `rtk bypass <command>` for exact unfiltered output. Review hook changes through Codex's native controls.

Research dependency and integration choices against maintained primary sources. Use Context7 for focused questions with the project's version when available. For cross-module investigation, use Graphify only in an eligible, explicitly scoped worktree and respect project exclusions. Keep Codex Home outside indexing. The authorized writer runs the command below for first preparation or after relevant edits. Read-only helpers reuse that graph. Pass the absolute root as `project_path` on each query and verify consequential findings against source. Use direct source inspection for private Codex state, uncertain results or unavailable integrations.

```bash
python3 "${CODEX_HOME:-$HOME/.codex}/workflow/prepare-graph.py" /absolute/worktree
```
