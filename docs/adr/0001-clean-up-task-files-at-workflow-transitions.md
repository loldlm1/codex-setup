# Clean up task files at workflow transitions

Builds and test runs can leave gigabytes on disk after their results have been recorded. Every task, goal and story triggers cleanup at integration, merge, completion, handoff and deferral. This applies wherever the task put its files, including local state, temporary directories and Git worktrees.

The implementer identifies the exact paths safe to remove and signs off on them. If the original implementer is unavailable, a replacement implementer inspects the files and can give that sign-off. The root orchestrator verifies the transition, current ownership and use, and continued access to required evidence before removing signed-off paths. A solo CLI owner performs both roles. The [cleanup procedure](../../workflow/execute.md#clean-up-task-files) covers worktree retirement and measurement of space recovered.

At handoff or deferral, keep the smallest usable set for the next action. Record the revision, that action, and why each retained path is needed in the existing closeout. Preserve unintegrated work, required evidence, and files with a live consumer. For example, a failure trace may be needed to resume an investigation while its compiler output can be rebuilt. Historical leftovers are reviewed separately.
