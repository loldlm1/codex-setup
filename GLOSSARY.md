# Codex workflow glossary

## Codex Home

The active Codex user directory, selected by `CODEX_HOME` and otherwise `~/.codex`. It holds the global instructions, user configuration, and private state.

**Fresh home.** A Codex Home whose directory is absent or confirmed empty before setup starts.

**Existing home.** A Codex Home with prior contents. Setup also treats a home as existing whenever it cannot establish that the home is fresh.

## Portable setting

A preference the operator wants to carry to a new Codex Home. A value the operator has already chosen in that home takes precedence over the shared default.

## Operating contract

The shared procedures, authorization boundaries, and evidence requirements used with the applicable project instructions. [Global instructions](AGENTS.md)

## Execution mode

An application’s agreed way of carrying out the shared operating contract. The mode identifies who performs implementation and review.

**Native (`native`).** The Codex CLI or Desktop mode that uses the applicable delegation and independent review procedures.

**Chat-sequential (`chat-sequential`).** The Chat Project mode in which one coordinator implements and performs sequential Standards and Spec self-reviews. A requirement for independent review calls for a separate reviewer.

## Root orchestrator

The agent accountable for the whole task, including assignments, grants, integration, and final verification when work is delegated.

## Implementer

The owner of an assigned deliverable and its focused validation.

## Read-only helper

A delegate who inspects only the granted sources and returns findings within the assigned bounds.

## Worker capacity

The tightest applicable host, project, operator, resource and phase limit. Count active workers, separate native roots, unresolved allocations and unused granted positions once each. Verify the native concurrency the work will rely on. [Allocation walkthroughs](workflow/execute.md#allocation-walkthroughs)

## Generation-only worker

A delegate authorized to write named artwork outputs in a dedicated staging area. The implementer owns import and production edits. The delegate consumes worker capacity while the grant is outstanding. [Artwork grants](workflow/execute.md#delegate-a-collection-of-assets)

## Image allowance

One paid-image budget shared by root and workers for a task or Story, authorized persistently or by explicit approval. A total can be unlimited or capped. Each attempt still reserves a finite amount until root reconciles its cost. [Shared image allowance](workflow/image-generation.md#share-one-approved-allowance)

## Native operational readiness

Observed operation of a needed tool or capability in the intended Codex context. [Readiness checks](workflow/readiness.md)

## Capability check

An observation that establishes whether a particular environment can perform an operation the project needs. A passing result for a product revision requires evidence from the applicable acceptance check on that revision.

**Approved fallback.** An alternative way to satisfy the same check within the project's existing authorization when the primary environment lacks a required capability.

## External runner

A service outside the Chat sandbox that runs approved checks for eligible pull requests and returns evidence for the tested revision. Its authorization is scoped to the repository and named checks.

## Task files

Worktrees, outputs, evidence, and temporary files attributable to a particular task and its consumers. [Cleanup procedure](workflow/execute.md#clean-up-task-files)
