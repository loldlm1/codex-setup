# Review the integrated Story

Some defects appear only when tickets run together. Running a Standards and Spec pair on every ticket would repeat work and still leave those interactions unchecked. The mandatory pair reviews the complete integrated Story.

The [root orchestrator](../../GLOSSARY.md#root-orchestrator) carries approved work through verification, independent review and corrections to user QA. Each ticket keeps its focused checks and any required specialist or independent assessments. Standalone Matt implementation and review retain both independent reviewers for their own scope.

Matt delegates ticket integration to a merger. We use [the same handoff](../../workflow/execute.md#worker-handoff-and-integration) for corrections and QA amendments so each checkout has one writer and root can verify the result independently. Only the fresh merger may integrate the verified commit at the pinned tip. A target-branch merge requires separate approval.

The orchestrator uses a short [handoff](../../GLOSSARY.md#handoff) to verify integration and follow up on gaps. Both reviewers work independently in parallel from the original baseline to the same current revision, with the full change available to each. [Execution contract](../../workflow/execute.md#review-and-one-pr)
