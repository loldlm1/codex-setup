# Engineering playbook for ChatGPT Projects

Kit version: 1.7.0

## 1. Startup and capability

Use the Project instructions, the application’s `AGENTS.md` where present, approved decisions, and this playbook. Before the first task that depends on the environment, verify the operations it needs: repository and revision access, file transfer, dependencies, and runners. Start with bounded reads and checks. Verify write capability through the first authorized operation and reconcile state if the outcome is uncertain. An available capability lets you attempt a check. Only a check run on the required inputs qualifies that revision.

## 2. Choose the entry point

For a small fix with a clear outcome, inspect the behavior, make a bounded change, and run the relevant check within existing authorization. Resume an approved ticket from its scope and tests. Use the full §9 lifecycle for a Story that needs a spec, tickets, and review. First-time application setup and a compatibility assessment of an existing repository are separate choices that require explicit selection. Installing the kit preserves its conventions.

Start with the problem and user workflow. Ask one essential question at a time. Record requirements, hypotheses, decisions, and open questions. Agree on an MVP, exclusions, observable criteria, and QA. An idea is enough to start. Prepare architecture and a repository when the product and its constraints justify them.

## 3. Reference stack

For a new web app, consider a modular monolith with React/TypeScript/Vite, Tailwind and shadcn/ui, FastAPI/Pydantic/SQLAlchemy/Alembic/Psycopg, and PostgreSQL. Adapt the choice to the application. Keep dependencies isolated, lockfiles and commands reproducible, the API clear, and the UI accessible and responsive.

## 4. Hosting

Compare options such as Vercel with managed PostgreSQL and a Linux VPS with Docker Compose, a TLS proxy, and PostgreSQL. Verify current compatibility, commercial terms, regions, persistence, process and connection limits, backups, and total cost. Record the reasons and keep the existing provider, Docker setup, and checks when adopting the kit. If Chat lacks Docker, verify affected criteria on an authorized host. Keep SPA and API routes distinct, scope secrets by environment, and run migrations in a controlled way. For Compose, protect the database network and volumes. Hosting approval is distinct from authorization to purchase or deploy.

## 5. Repository documentation

Document real commands, module boundaries, security, QA, and deployment. Add a glossary, specs, and ADRs when they help preserve decisions. Keep root `AGENTS.md` concise. Nested instructions cover area-specific details.

### 5.1. Application versioning

The application version is independent of the kit. Start a new working application at `0.1.0` and preserve existing conventions and numbering. Apply SemVer per Story or independently delivered change. Bump PATCH for compatible fixes, MINOR for compatible features and breaking changes in `0.y.z`, and MAJOR for breaking changes from `1.0.0` onward. The first stable release requires approval. Tickets, commits, and redeploys within a delivery share its version.

Agree on the target version during spec. Update the canonical source (`VERSION` or its existing equivalent), changelog, and affected consumers in the same PR. If metadata or locks reflect the version, update them with their package manager. Derive the visible UI version and `/api/version` from the frontend and backend artifacts. Before merge, reconcile the target and repeat affected checks. Verify the integrated version afterward. Tags, releases, and deployment have their own authorizations and evidence.

## 6. Conventions and local mode

Record the approved mode, local commands and requirements, and a reference to the current playbook in Sources in the application instructions. Keep the revisions needed to reproduce decisions and evidence in the Story. Update the repository within authorized work. Apply real delegation in `native` and the single-coordinator workflow in `chat-sequential` (§9).

## 7. Focused QA

- Apply TDD at agreed public interfaces. Derive the expected result from the approved criterion. Observe RED for the expected failure, make the smallest change, and observe GREEN. Validate prose and simple configuration directly.
- Use existing runners. For the reference stack, Pytest and FastAPI TestClient cover logic and requests, and Vitest, React Testing Library, and MSW cover UI behavior. Use isolated PostgreSQL with synthetic data if you need to verify its semantics. Avoid GitHub Actions and heavy E2E suites as kit defaults. Keep existing approved gates.
- For affected UI, inspect layout in a real browser at 375, 768, and 1440 px, or the agreed widths. Check overflow, states, and relevant navigation. jsdom covers DOM behavior. Layout evidence requires a browser.
- Run affected tests and checks per ticket. For the Story, complete the applicable suite, lint, typecheck, build, migrations, and relevant visual or security checks. Record the command, result, revision, test count when reported, and missing checks. An environment failure or omitted run leaves the dependent step blocked.

## 8. Offline preparation

### 8.1. Select the preparation

Reuse the environment, runner, and active ZIP when they cover the revision’s locks. For the dependent task, verify the target runtime, architecture, ABI/libc, space, transfer, and required binaries. Prepare resources only when a connected host can address an actual gap. Keep one helper and one self-contained ZIP per application and profile. Dependencies and caches must be compatible with the target sandbox.

### 8.2. ZIP contents

Include a Git bundle of authorized history or a verifiable SHA-pinned snapshot, locks, portable caches or a wheelhouse, restore commands, required resources, and minimal evidence. Verify available provenance and digests for resources. The manifest identifies the application, repo/SHA/tree, profile, runtimes, locks, provenance, and inventory with sizes and SHA-256 hashes. Provide the SHA-256 of the completed ZIP over a trusted channel. Exclude secrets, real data, `.venv`, `node_modules`, global caches, unrelated history, and Docker images by default.

### 8.3. Connected-host helper

Provide one helper with a reproducible host command and declared prerequisites. Before downloading, verify selected runtimes with real operations, permissions, space, and the output location. Run as a regular user. Privileged installation requires specific authorization, an opt-in for the agreed packages, and elevation limited to the operation that needs it. Preserve global runtimes, credentials, and host security settings.

Materialize the exact SHA and reuse compatible caches. Rehearse restore and a representative check from the completed ZIP in a clean directory, with offline installation and only the declared prerequisites. Verify inventory and profile. Provide the ZIP without overwriting another file, along with its name, SHA-256, test results, and remaining checks in Chat. Keep the previous ZIP until the new one is verified. Record the actual helper result separately from application QA.

### 8.4. Resume a Story and verify the revision

1. Inspect the working copy and preserve edits, including untracked files. Reuse a working environment when it matches the inputs. If updates would risk overwriting edits, materialize the revision in a separate directory.
2. Read the Story, its tickets, and the same PR in the application tracker. Recover the original baseline, current head SHA, mode, conventions, decisions, authorizations, findings, pending evidence, and next step. Treat the packaged SHA as the source for preparation.
3. If a ZIP is needed, verify that its bytes reach the sandbox from Sources. Check identity, profile, SHA/tree, CRC, manifest, locks, and an external SHA-256 when available through a trusted channel before running the restorer. Extract into an empty directory and check nested archives too. Reject duplicates, oversized members, absolute or escaping paths, devices, and unsafe links.
4. Restore offline with isolated caches, require the target profile, and verify the restored tree. If the ZIP is older, retrieve the pinned current head SHA, including deletions (§10.2), and verify that current locks allow dependency reuse. Check runners and inputs in Chat.
5. Run a representative check with a known expected result, exercising a change after the ZIP when applicable. Record the command, environment, result, and SHA in the existing Story or PR. Resume the first authorized step when the required check passes.

If access is missing, recover transfer of the existing file. For an unreadable or corrupt ZIP, recover an intact copy. If the ZIP is missing or incompatible, locate a compatible copy or prepare another only if the current environment needs it. After a lock or runtime change, identify the incompatible resource before rebuilding. Working dependencies can make restoration unnecessary. If unpublished work is missing, look for a copy that contains it and preserve what can be recovered.

### 8.5. PostgreSQL, Compose, and browser

Qualify each capability. Use real, isolated PostgreSQL for transaction, type, or migration requirements. Verify Compose build, startup, proxy, persistence, and restore against approved criteria. Use a functioning browser for visual QA. If Chat cannot run a required check, agree on a bounded, authorized external check. Link SHA/tree, environment, locks, command, and redacted evidence. Record host and Chat results with their actual environments. An available binary or partial check establishes only what was observed.

## 9. Matt workflow and delivery

### 9.1. Mode selection

The application owner explicitly selects `chat-sequential`. Record the choice in Project instructions before there is a repository and in `AGENTS.md` and the Story or PR when they exist. Record its scope and reuse it while it applies to the same application. If `native` is selected, use the application’s Codex CLI or Desktop contract, with fresh workers and its required independent Standards and Spec reviews (§16).

### 9.2. Sequential implementation

1. **Grill-with-docs and To-Spec.** Clarify the problem, decisions, scope, exclusions, criteria, tests, and target version. Obtain applicable approval before starting the next phase.
2. **To-Tickets.** Preview the deliverable, criteria, tests, dependencies, and blockers, plus a recommended OpenAI model and reasoning effort from the available options and a one-sentence reason. Preserve approved details in each published ticket, including in a local tracker. In `chat-sequential` these settings are advisory. Record effective settings only when observable.
3. **Readiness and Implement-Spec.** After explicit implementation selection, verify necessary capabilities. One coordinator implements one ready ticket at a time. Preserve the accountable owner, immutable original baseline, integration tip, scope, and grants. Apply TDD and verify integration before unblocking dependent work. Use one branch and PR per Story. Open a draft PR during implementation when authorized.
4. **Initial QA and review.** Complete the Story’s technical and version checks against the published content. Perform both self-reviews (§9.3) before requesting User QA.

### 9.3. Standards and Spec

First perform **Standards Review** on the full diff from the baseline. Include interfaces and callers, correctness, regressions, security, dependencies, tests, conventions, and documentation. Fix findings and revalidate before **Spec Review**, which checks each criterion, scope, and exclusions against observable evidence derived from the requirement.

Record findings, impact, fix, commands, and results by axis in the Story or PR. If the SHA changes, repeat affected checks and reviews and justify any reused evidence. Initial QA and both axes must cover the same final SHA. Document missing required evidence and keep the PR in draft while it is outstanding.

### 9.4. Independent review

Identify the coordinator’s reviews as self-reviews. A binding independence requirement calls for a separate reviewer and their evidence for the applicable revision. If another environment is needed for that evidence, agree on the change. Preserve required QA and review gates in either mode.

### 9.5. Approvals and handoff

Keep the existing Story or PR as the record for resuming. Record repo, baseline, head, execution mode, scope, authorizations, results, blockers, and next action. Distinguish spec and ticket approval, implementation, technical readiness, owner acceptance, merge authorization, publication, and deployment. Apply approved amendments on the same PR and repeat affected checks. Include version and changelog in the original delivery.

## 10. Connector-first and Git

### 10.1. Transport and execution

In approved `chat-sequential`, use the GitHub connector for remote operations and the sandbox for edits and tests. Local Git or `gh` can help when available. A verifiable equivalent suffices unless a binding local requirement specifies otherwise. Use credentials managed by the authorized environment and verify actual read, transfer, write, and execution capabilities separately.

### 10.2. Materialize by SHA

Pin the repo, target, and head SHA. Retrieve inventory and content from that SHA. Check pagination, truncation, hashes, modes, and relevant resources such as binaries, LFS, submodules, and symlinks. Ensure paths stay within the destination. Use a partial snapshot for bounded checks only if it includes all their inputs. Full review requires the entire diff and relevant callers. Preserve unpublished changes and the original baseline.

### 10.3. Guarded publication

Before editing or publishing, verify local and remote state and protect other people’s work. Publish authorized changes as a coherent commit. For multiple files, use the verified base tree and parent and preserve entries and modes outside the change. Apply deletions or renames explicitly. Guard branch updates with the expected SHA or an equivalent safeguard, without force. If the branch advances or an outcome is uncertain, inspect remote state and reconcile it before retrying. Verify the resulting head, parent, tree, and diff.

### 10.4. Evidence identity

Demonstrate that tested inputs, including code, configuration, tests, locks, and resources, correspond to the published SHA. If that identity is uncertain, retrieve the SHA and rerun affected checks. Record results and revision in the Story or PR and obtain the complete baseline-to-head diff for both review axes. Alternative transport preserves the same evidence and authorization requirements.

### 10.5. Merge and sync

Request User QA when the technical gate passes. Before authorized merge under the project’s agreed strategy, verify the repo, target, current head, approvals, protections, and checks. Use an expected-head guard when available. Afterward verify the actual merge, SHA, integrated version, and ticket closures. Use closing references when delivering the full original scope. Keep blockers and pending work in the same PR while it is open.

## 11. Security and robustness

Validate inputs server-side and verify authorization on sensitive operations. Protect secrets and private data, use least privilege and parameterized queries, and redact logs. For important data, plan migrations, backups, and a verifiable restore. Review limits, failures, and concurrent states according to risk.

## 12. Scaling

Measure latency, errors, resource use, connections, and cost before changing architecture. Improve the queries and resources implicated by those measurements first. Add caching, queues, or separate services when measured needs justify them.

## 13. Change of environment

If a required capability is missing, identify dependent work and seek an approved alternative. Agree on a move to another environment when warranted. Carry decisions, baseline, head, unpublished changes, results, mode, authorizations, blockers, and next action in a handoff free of secrets.

## 14. Communication

Distinguish observations, decisions, and proposals. Ask when the answer materially changes scope, design, or outcome. At delivery, report completed work, checks, limitations, and any pending action.

## 15. Completion and cleanup

Before User QA, confirm criteria, conventions, checks, and reviews for the final SHA. Document limitations and residual risks. After acceptance and applicable authorization, verify actual merge and sync (§10.5).

At integration, completion, pause, or handoff, identify owned temporary files by path. Verify ownership, consumers, and access to required evidence before retiring them. Preserve pending changes and the active ZIP. Record removed and retained paths, reasons, and recovered space.

## 16. Project profile and global configuration

The kit covers Chat’s workflow without an external configuration repository. If the application uses `native`, follow its Codex installation’s execution contract and project instructions. The local `chat-sequential` choice applies to the approved application and preserves any binding independence, evidence, or authorization policy.
