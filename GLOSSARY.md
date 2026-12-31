# Codex workflow glossary

## Codex Home

The active Codex user directory, selected by `CODEX_HOME` and otherwise `~/.codex`. It holds the global instructions, user configuration, and private state.

**Fresh home.** A Codex Home whose directory is absent or confirmed empty before setup starts.

**Existing home.** A Codex Home with prior contents. Setup also treats a home as existing whenever it cannot establish that the home is fresh.

## Portable setting

A preference the operator wants to carry to a new Codex Home. A value the operator has already chosen in that home takes precedence over the shared default.

## Operating contract

The shared procedures, authorization boundaries, and evidence requirements used with the applicable project instructions. [Global instructions](AGENTS.md)

## Root orchestrator

The agent accountable for the whole task, including assignments, grants, capacity, shared progress and verification of delegated work. [Integration responsibilities](workflow/execute.md#worker-handoff-and-integration)

## Professional role

The responsibility and technical specialty a worker brings to one assignment. The worker's grant defines what it may access or change.

## Operator pin

A model or reasoning effort the operator explicitly requires. Approving a recommendation leaves the choice with the **root orchestrator**.

## Handoff

The shared record of what is approved, who owns the work, which revision was verified and what remains. It links to the evidence needed to continue or review the work.

## Implementer

The owner of an assigned deliverable and its focused validation.

**Corrective implementer.** The **implementer** responsible for resolving the combined findings of a **review round** and showing how each correction was verified.

## Review round

One pair of independent Standards and Spec assessments run in parallel on the same complete change at the same revision. Rechecking a corrected revision counts as another round for the same scope.

**Specialist assessment.** A separate check required by a selected workflow, such as a design review. It does not replace either assessment in a **review round**.

## QA amendment

A change requested and approved by the user during QA. Its **review rounds** count separately from those for the original scope.

## Read-only helper

A delegate who inspects only the granted sources and returns findings within the assigned bounds.

## Worker capacity

The number of workers allowed by the tightest applicable host, project, operator, resource and phase limit. Waiting workers, unresolved assignments and unused reservations all occupy capacity. [Allocation walkthroughs](workflow/execute.md#allocation-walkthroughs)

## Generation-only worker

A delegate authorized to write named artwork outputs in a dedicated staging area. The implementer owns import and production edits. The delegate consumes worker capacity while the grant is outstanding. [Artwork grants](workflow/execute.md#delegate-a-collection-of-assets)

## Image allowance

One paid-image budget shared by root and workers for a task or Story, authorized persistently or by explicit approval. A total can be unlimited or capped. Each attempt still reserves a finite amount until root reconciles its cost. [Shared image allowance](workflow/image-generation.md#share-one-approved-allowance)

## Native operational readiness

Observed operation of a needed tool or capability in the intended Codex context. [Readiness checks](workflow/readiness.md)

## Capability check

An observation that establishes whether a particular environment can perform an operation the project needs. A passing result for a product revision requires evidence from the applicable acceptance check on that revision.

**Approved fallback.** An alternative way to satisfy the same check within the project's existing authorization when the primary environment lacks a required capability.

## Task files

Worktrees, outputs, evidence, and temporary files attributable to a particular task and its consumers. [Cleanup procedure](workflow/execute.md#clean-up-task-files)
