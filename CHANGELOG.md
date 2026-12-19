# Codex setup changelog

The compatibility contract for the portable setup release covers the documented installer commands, installation layouts, and shared native workflow. [Canonical version](VERSION)

- **PATCH** for backward-compatible fixes.
- **MINOR** for backward-compatible additions and deprecations. Document the replacement when deprecating an interface.
- **MAJOR** for incompatible changes to a promised installer interface, installation layout, or workflow. Explain how existing homes and projects can migrate.

Bump the version once per delivered change or bundle at its highest compatibility impact. Record applicable migrations and keep published release contents immutable. [SemVer 2.0.0](https://semver.org/spec/v2.0.0.html)

## 2.1.0

- Sizes native Story teams against verified capacity and applicable limits while retaining the three-implementer limit and independent Standards and Spec reviews. Allows a generation-only worker to stage named assets alongside independent implementation. [Execution contract](workflow/execute.md)
- **Paid image defaults.** A private `OPENAI_API_KEY` in `.private/images.env` authorizes unlimited spending for tasks and Stories without repeated approvals. This applies to existing key-only files too. Explicit settings still win. Before adding a key or upgrading, choose any [manual approval, scope or spending limits](README.md#private-image-settings).
- Adds image route preferences and a [shared allowance](workflow/image-generation.md#share-one-approved-allowance) per task or Story. Concurrent attempts and retries still require finite reservations and verified settlement. Native generation uses Codex sign-in where supported.
- Adds a direct Images API client for generation and edits with keyless previews, streaming previews, SVG and GIF options, structural output checks, redacted rejection details and separate usage and cost evidence. Both API clients share the same allowance. [Direct client](workflow/image-generation.md#preview-the-direct-client)
- Adds separate opt-in private examples for tool credentials and image settings, plus local readiness checks. Keyless installation remains the default. Setup, retries, rollback and uninstall preserve operator-managed files and links. [Private configuration](README.md#private-tool-credentials)
- Supports upgrades in both existing layouts. Preview and apply from the reviewed checkout, then verify the applied revision. [Install or update](README.md#install-or-update)

## 2.0.0

- **Breaking changes.** Fresh homes use workspace write access, on-request approvals and native model defaults. Full access requires an explicit choice. GitHub CLI is now required. Context7, Graphify and Chrome DevTools are opt-in. Existing homes keep their preferences, including absent permission keys.
- Adds prerequisite checks, guided configuration, previews, update checks, interruption reporting, rollback and uninstall. Setup verifies [Matt 1.3.2 at a new revision and RTK 1.3.0](installer/pins.py). Existing Graphify installations require a [separate upgrade](README.md#on-demand-graphify).
- Previews launcher changes and hook conflicts. Checks for conflicting guidance saves during updates, rollback and uninstall. Preserves absent permission keys when a configuration appears during startup or a guide changes before retry. Checks for later Matt edits during rollback and refuses rollback without an undo record.
- Shortens startup guidance and keeps independent review for Stories and standalone reviews. Includes [English](chat-project/en/README_START_HERE.md) and [Spanish](chat-project/README_START_HERE.md) starter kits at 1.7.0.

### Upgrade directly from 1.0.0

Close clients, editors and all other writers before changing the installation. Use the reviewed 2.0.0 checkout for a separate installation. For a Git-backed home, fast-forward in place or use `--migrate` to [relocate the checkout](README.md#migrate-a-co-located-checkout) from a source with the same origin and shared history. Follow [Install or update](README.md#install-or-update), then check `python3 setup.py --status` and review the native hook in each client you use.

The supported target is Ubuntu 26.04 LTS x86-64. Keep the private recovery records. [Rollback](README.md#recover-an-interrupted-or-failed-update) cannot undo a separate Git update, and [uninstall](README.md#remove-the-setup) can reverse only changes with recorded ownership.

## 1.0.0

- Establishes versioned releases for both a Git-backed Codex Home and installation from a separate checkout.
- Adds read-only status for the version and source commit of the last successful installation. A home without a reliable record reports an unknown applied version.
- Applies trusted-machine defaults to confirmed fresh homes. Existing and uncertain homes preserve their permission choices, including absent keys.
- Supports retrying setup and restoring the matching configuration, hooks, guidance, and installer state as a set.
- Carries each ticket's approved model, reasoning effort, and rationale from preview into native dispatch. Coordinators can choose any suitable OpenAI pair available to the role. They preserve operator selections and record any in-budget substitute before dispatch. When a pinned setting is unavailable or no suitable substitute fits, the affected ticket waits and independent ready tickets can continue. [Delegation policy](workflow/execute.md#delegate-model-and-reasoning-effort)
- Records answers to seven evidence questions in each setup upgrade PR, covering sources, Matt compatibility, the persona files, integrations, maintainability, delegation, and optional memory. [Review a setup upgrade](README.md#review-a-setup-upgrade)

### Starter kit and dependency pins

The checkout includes the Spanish ChatGPT Project starter kit **1.6.2**. The kit, consuming applications, and upstream tools use their own versions. [Starter kit guide](chat-project/README_START_HERE.md)

- Matt Pocock's skills **1.3.2** at commit `4ae2317ddb22b046e26455e4f9c9b3aaaf62212d`.
- RTK **1.2.0** with the published archive checksum for each supported platform.
- Graphify CLI and MCP **0.9.112**, installed during on-demand graph preparation.
- Chrome DevTools MCP **1.10.1** for the optional integration and migration of its former launcher.

### Upgrade from an unversioned setup

Close clients and make the recovery backup before updating. For a Git-backed home, review and fast-forward the checkout before running setup. For an existing separate installation, run setup from the reviewed checkout. A successful run establishes the first applied release record. [Install or update](README.md#install-or-update) · [Recovery backup](README.md#recover-an-interrupted-or-failed-update)

To move Git outside Codex Home, use the separate-checkout migration and keep the verified private recovery copy. If the legacy Context7 helper uses a saved credential, configure its private environment variable before retrying. [Migration procedure](README.md#migrate-a-co-located-checkout)
