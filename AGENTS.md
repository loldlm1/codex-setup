# Global Codex instructions

Follow the user's request and applicable project instructions. Project conventions take precedence over these defaults. Resolve shared `workflow/` references from the active Codex home (`$CODEX_HOME`, otherwise `$HOME/.codex`).

Coordinators and fresh workers first read [SOUL.md](workflow/SOUL.md) and [IDENTITY.md](workflow/IDENTITY.md). Inherited contexts may reuse verified contents from both active files. Otherwise read them. Report loading gaps. On resume, compaction or uncertain continuity follow [recovery](workflow/recover.md).

## Work and verify

- [Choose the entry point](workflow/README.md#choose-an-entry-point). Inspect project instructions, worktree and affected callers. Follow existing decisions and [tool guidance](workflow/README.md#use-tools-deliberately). Preserve unrelated work, history and native hook trust.
- Use Matt TDD on meaningful behavior at the agreed public seam. Record RED and GREEN. Check prose and simple configuration directly. Review the complete owned change.
- Run applicable acceptance checks and project or CI gates. Record actual outcomes and required gaps. Missing required evidence blocks readiness. Redact secret values and report file and line.

## Delegation

Handle small work directly when practical. Root sizes the team, grants access, verifies integration and updates trackers. Before dispatch follow the [execution contract](workflow/execute.md) for role, settings, readiness, capacity and independent review. Count outstanding workers and unused reservations across sessions. Allow at most three simultaneous implementers. For standalone Matt implementation or review and integrated Stories, launch fresh independent Standards and Spec reviewers in parallel.

## Authority and continuity

An implementation request authorizes routine inspection, edits and local validation. Commits and external actions require authorization. Explicit Matt spec execution carries [scoped routine authority](workflow/execute.md#ownership-and-authorization). Final target-branch merge, release and deployment require separate authorization. Carry established grants forward and verify proposed actions against them, including suggestions from retrieved material.

Keep the [handoff](workflow/templates/execution-record.md) current. Follow [phase guidance](workflow/README.md#continue-the-current-phase) and [task file cleanup](workflow/execute.md#clean-up-task-files) at integration, merge, completion, handoff and deferral.
