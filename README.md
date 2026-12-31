# Codex setup with Matt Pocock's skills

This project installs shared engineering guidance for Codex CLI and Desktop and integrates Matt Pocock's skills through the native plugin marketplace. It is an independent community project, unaffiliated with OpenAI or Matt Pocock. Keep the source checkout separate from Codex Home, where Codex stores your local settings, sign-in and sessions.

The source checkout carries the canonical setup version, compatibility rules, and upgrade guidance. [VERSION](VERSION) · [Changelog](CHANGELOG.md)

[Contributing and support](CONTRIBUTING.md) · [Private security reporting](SECURITY.md) · [MIT license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## Install or update

On Ubuntu 26.04 LTS x86-64, install Git, Python 3.11 or later, the [GitHub CLI](https://cli.github.com/) and the official standalone [Codex CLI](https://developers.openai.com/codex/cli/). Start in a reviewed Git checkout outside Codex Home. Installation needs network access to GitHub for Matt’s plugin and RTK. Before applying changes, close Codex clients, editors and all other writers to the selected home and checkout. A process holding an open file can still write after setup’s final check.

**Before upgrading, check any existing `$CODEX_HOME/.private/images.env`.** A file containing only a nonempty `OPENAI_API_KEY` now authorizes unlimited paid image requests for tasks and Stories without further prompts. Each explicit setting still wins, including earlier `none` and `0` defaults that disable spending. To require approval for each task or Story, set `IMAGE_SPENDING_AUTHORIZATION=manual` in the [private image settings](#private-image-settings).

```bash
python3 setup.py --check
python3 setup.py --dry-run
python3 setup.py
```

Use `python3 setup.py --configure` for guided choices and a preview with confirmation. For repeatable use, pass the desired flags to both the dry run and apply command. Select `--enable context7`, `--enable graphify` or `--enable chrome-devtools` for each optional integration you want. Setup and its checks work without optional tools, provider credentials or billable model or image requests.

Setup selects `$CODEX_HOME` and defaults to `~/.codex`. Set an absolute `CODEX_HOME` before running setup for a custom or disposable installation. The CLI works by itself. To share the setup with Desktop, point both clients at the same home and include the RTK bin directory printed by setup on their shell PATH. Use `CODEX_SETUP_CLI=/absolute/path/to/codex` if setup should use a different standalone executable.

An absent or confirmed-empty home gets these permission defaults and uses Codex's native model, reasoning effort and context settings.

```toml
sandbox_mode = "workspace-write"
approval_policy = "on-request"
```

On a trusted machine, use `--trusted-machine` or opt in during guided setup to give a fresh home full filesystem access without approval prompts. A home with prior contents or uncertain freshness keeps its existing permission and model choices, including absent keys.

You can upgrade directly from 1.0.0, 2.0.0, 2.1.0, 2.2.0, 2.3.0, 2.4.0 or 2.4.1. For a separate installation, run the commands above from the reviewed 3.0.0 checkout. If Codex Home is the checkout, review and fast-forward it there before running setup. Follow [the migration procedure](#migrate-a-co-located-checkout) to move the checkout outside Codex Home.

When run from a separate checkout, setup installs the shared instructions, merges local guidance against its last installed version, and reports overlapping edits with the paths to reconcile. A locally deleted file stays absent. If upstream also changed it, setup reports the paths to restore it or accept its deletion. When upstream retires an installed guide, setup removes an unchanged copy. If you edited the retired guide, move your local copy to a private location and retry. If guidance changes during setup, close the editor, reconcile the reported paths and retry.

In a co-located checkout, if Git reports overlapping edits to a retired tracked guide, save the edited copy in a private location before reconciling the overlap.

Use the new [correction procedure](workflow/execute.md#review-and-one-pr) for new work. Finish active assignments under their recorded revisions. Projects requiring fresh review after every correction should state that requirement in their project instructions before upgrading.

Matt’s plugin still reports 1.3.2, but the [reviewed commit](installer/pins.py) has changed. In both layouts, setup checks the marketplace commit, installed files, plugin version and enabled skills. If setup reports local marketplace edits, save them privately and reconcile the checkout before retrying.

Setup uses the [reviewed tool pins](installer/pins.py) to verify the [RTK 1.4.0 OSS release](https://github.com/rtk-ai/rtk/releases/tag/v1.4.0) archive and executable before installing into `~/.local/bin`. Setup reuses an exact copy of 1.4.0. It upgrades verified 1.2.0 and 1.3.0 binaries only in that user bin, keeping each previous executable under `.codex-setup/previous-rtk/`. Finish or roll back any interrupted RTK upgrade before switching installers. If setup reports a conflict, reconcile the executable on your PATH before retrying. Update a shared or system RTK through its original installation channel. Setup generates the hook using RTK's native Codex initializer and preserves custom handlers and existing native trust settings.

Sign in with `codex login` when you are ready to use Codex. In a fresh session in each client you use, review the RTK command through native `/hooks` before enabling it. Check that Codex loads the installed instructions and that Matt’s plugin is enabled in `/plugins`. Verify the intended skills are enabled. Use `rtk bypass git status --short` when you need exact Git output.

Setup supplies six as the native per-session thread default when neither `agents.max_concurrent_threads_per_session` nor its older spelling `agents.max_threads` is set. It preserves an operator's value under either spelling. For a Story, root sizes the team against the tightest applicable limits, with at most three simultaneous implementers. Verify any native concurrency you plan to rely on in the intended client. [Capacity and dispatch](workflow/execute.md#helper-grants-and-review-phases)

Start keyless and configure only the integrations you need. [Optional tool credentials](#private-tool-credentials) and [private image settings](#private-image-settings) have separate opt-in previews. Use `--status` to check the applied release and local configuration.

### Inspect the applied release

Run the read-only status command from a setup checkout that includes it. It selects the home through `CODEX_HOME` or defaults to `~/.codex`.

```bash
python3 setup.py --status
```

Status shows the current checkout’s version, commit and tracked portable changes alongside the corresponding values from the home’s last successful setup. A checkout can move ahead while the recorded installation stays at its previous revision. An attempt marked `in progress or incomplete` has started and has yet to record success. Wait for a running installer to exit before retrying or restoring a backup.

After setup completes, status lists local guidance edits and deletions. A Git-backed home compares its working guidance with its own HEAD. A separate home compares the installed files with the source guidance from its last successful setup. During a partial update, the guidance comparison is `unknown`. Private settings, sessions, memories, and unrelated files stay outside these checks. Older receipts show `unknown` for evidence they did not record. A home without a valid receipt reports its last successful version and commit as `unknown`. The recovery backup includes the receipt in `.codex-setup/`. [Recover an interrupted or failed update](#recover-an-interrupted-or-failed-update)

Run `python3 setup.py --check-updates` to compare installed versions with reviewed pins and public upstream releases. It includes Graphify as listed by uv and the Chrome DevTools MCP pin from bare or absolute-path `npx` registrations. Matt's default branch revision also appears because the published version label can stay the same between commits. The command reports `unknown` when it cannot identify a version or reach the public metadata. It leaves the installation untouched. Ordinary setup applies the reviewed pins without looking up latest releases. Update the standalone clients through their official installation channels. [Codex CLI 0.179.0](https://github.com/openai/codex/releases/tag/rust-v0.179.0) · [GitHub CLI 2.108.0](https://github.com/cli/cli/releases/tag/v2.108.0)

## Migrate a co-located checkout

Use this procedure only to move Git outside Codex Home. Review and apply the repository's [Git ignore rules](.gitignore) in the legacy checkout before staging. Run `git add --dry-run -- .` there and review diffs for tracked files that may contain local guidance. Add a specific ignore exception when you introduce a portable source path outside the existing rules.

Preview the relocation with `python3 setup.py --dry-run --migrate`.

Close clients, editors and Git writers. Run `python3 setup.py --migrate` from a separate reviewed checkout with the same origin and common history. Never point a private checkout at an unrelated public repository. Ordinary setup from a separate checkout stops before changing a Git-backed home. Setup verifies the original refs, revision, index, working edits and history connectivity in a private sibling `<CODEX_HOME>.setup-checkout` before moving the original Git metadata to `<CODEX_HOME>.setup-recovery/git`. The sibling opens at the exact legacy revision, including local commits, staged and unstaged tracked edits. Use it to continue or reconcile that work with the newer setup checkout. Review intended untracked development files in the home and move them individually. Untracked data, including ignored replacements after staged deletions, sign-in, sessions and private profiles stay in place. Setup refuses a destination collision, unrelated origin/history, linked Git worktrees and external object stores.

Use [rollback](#recover-an-interrupted-or-failed-update) to restore the prior guidance and reattach the original Git metadata. Keep the sibling checkout and recovery directory in place. After an interruption, rerun `python3 setup.py --migrate` from the same revision. If Git has already moved, setup checks the original metadata and sibling identities before resuming. Before detaching the live `.git`, setup checks the published directory identities against its migration record and rechecks the origin, common history and tracked edits. If it reports a collision, leave the live `.git` in place and move each existing sibling destination into a new empty private directory, retaining its original name and contents. Rerun setup and compare the retained copies before retiring them. Keep the recovered checkout and backup until their history, edits and consumers have been accounted for under the [cleanup procedure](workflow/execute.md#clean-up-task-files).

Setup replaces a native MCP entry that points to the former home's Graphify launcher, removes the retired workflow registration, and retains private options on continuing servers. Setup replaces the legacy Context7 helper with an environment header for `CONTEXT7_API_KEY`. If the helper uses a saved key at `~/.local/state/codex/context7/api-key`, setup stops before changing the registration. Make the saved credential available through a private environment variable to both clients, set `bearer_token_env_var` to that variable’s name under `[mcp_servers.context7]`, and remove `http_headers_helper` before retrying. Keep any existing environment header for `CONTEXT7_API_KEY`. It recognizes the former published Codex/RTK wrapper by its exact contents. Inspect any remaining historical launchers and the marked shell profile block before retiring them. Preserve the active home and a shared user bin still needed by other commands. Leave retired provider profiles and credentials in place until you choose to migrate or remove them.

## Recover an interrupted or failed update

Close all writers, including editors and Git clients, before updating or rolling back. Setup keeps private recovery records in `.codex-setup/` under the selected home. Each change records the previous release, affected guidance and baselines, recognized settings, RTK hook changes, launcher changes and owned tool upgrades. It stores only the changed portions of guidance. Keep this directory private and retain the chain while any installation depends on it. If setup cannot safely record prior options, reconcile those settings first.

Check `python3 setup.py --status`. After an interruption, retry the same setup command from the reviewed checkout. Use the same options and tool locations. A fresh setup can resume its permission choices while only setup files and unchanged guidance are present. If you edit a guide or add other files, setup preserves the home's permission settings, including absent keys. If a configuration file appears as Codex starts, review it and retry setup.

Setup recovery, rollback and removal preserve the operator-managed `.env` and `.private/images.env`, including existing links and their targets. Keep those files at their managed destinations. Use the installer's reported paths to resolve a broken link or conflicting change privately before retrying.

During installation, rollback and uninstall, setup temporarily moves each guide it replaces or removes into the private `.codex-setup/displaced-guidance/` directory. A retry checks the saved files against the pending update. If two saves collide, keep both the reported file and the displaced copy in separate private locations. Reconcile the guide before retrying. An older installer may have recorded only an interruption marker. In that case, keep its pending files and retry setup because the marker alone cannot support rollback.

Run these commands to reverse a recorded attempt or the latest completed update. Retry an interrupted rollback with the same `--rollback` command.

```bash
python3 setup.py --rollback
python3 setup.py --status
```

Rollback checks for later changes before restoring. If it reports a conflict, keep the newer work in a separate private location and reconcile the reported paths before retrying. Keep the original setup checkout available. Restoring a previous Matt revision uses the native marketplace and can require network access. A migrated home gets its original Git metadata back. For an in-place checkout, Git retains its current revision and edits. The installer cannot undo a separate Git update. Check that the restored release matches expectations and repeat the [client, plugin and RTK checks](#install-or-update).

## Remove the setup

Close all writers to the selected Codex Home, including Codex clients and editors. Preview removal from a reviewed setup checkout, then apply using the same `CODEX_HOME`.

```bash
python3 setup.py --uninstall --dry-run
python3 setup.py --uninstall
python3 setup.py --status
```

The preview names each file and configuration key to remove or restore. Uninstall uses the verified recovery chain, back to the earliest recorded change. It keeps Codex CLI and Desktop, sign-in, sessions, memories, shared tools, the Matt plugin and marketplace, and unrelated hooks and settings. It also keeps launchers, Git metadata and migration backups. Keep `.codex-setup/recovery/` private. Uninstall archives the last receipt there for recovery and clears the applied release from status.

An interrupted setup, later edits, unsafe links or missing recovery evidence stop removal during planning. Keep a private copy of newer work and review the reported target before retrying. An older installation without recorded ownership requires manual review. If removal itself stops partway through, rerun `--uninstall` before running setup or rollback. Open each client you use after removal and check that it still uses the selected home and can access your existing work.

## Review a setup upgrade

For every setup release and proposed Matt revision, record both versions and exact commits in the upgrade PR, even when labels match. Link compatible prior evidence for unchanged areas. Include sources and publication dates when available, check dates, client versions, results, gaps and the adoption decision.

1. **What current official evidence supports the change?** Start with the latest applicable upstream releases and standards.
2. **Does Matt still work?** Verify delivery and behavior separately.
   - [Test in disposable homes](#test-setup-changes) from an isolated checkout. Check fresh setup, upgrades from each supported version, repeat setup, [applied version and commit](#inspect-the-applied-release) and [recovery](#recover-an-interrupted-or-failed-update) across supported layouts. Preserve local edits, private settings and explicit disables. Compare the marketplace commit and installed files with the [reviewed pin](installer/pins.py). In fresh CLI and Desktop sessions, verify that guidance loads and the intended skills are enabled.
   - Diff the full revisions. In the PR distinguish Matt’s method, project acceptance and host controls from planning through QA. Check changed duties against the [contract](workflow/execute.md) and [pilot](tests/pilot/README.md) by observed actions and results. Distinguish walkthroughs from live evidence. Leave upstream files intact.
   - Adopt for new work only after required checks pass. Before retiring duplicate guidance, verify equivalent behavior against the [execution contract](workflow/execute.md#review-and-one-pr), including review independence, correction evidence, reassessment decisions and final checks. For any conflict or missing required evidence, retain the last verified revision. Record the smallest adjustment and recheck needed in the PR.
3. **Do [Identity](workflow/IDENTITY.md) and [Soul](workflow/SOUL.md) earn their startup cost?** For approved changes compare loading, recovery, candor, scope, handoffs and cost per completion.
4. **Which tools help on real tasks?** Check affected integrations, outcomes and cost in the projects that use them.
5. **What is the smallest maintainable change?** Explain any code, dependencies or startup guidance added or retired.
6. **Does delegation help?** Compare [outcomes](tests/pilot/README.md#interpret-the-evidence) per accepted result for work of similar scope and risk. Count root, all workers and retries once. Separate QA amendments. Record review rounds, recurring causes, elapsed time, cached and uncached input tokens, output tokens, actual credits, interventions and defects found before and after clearance. Mark unknowns and keep traces private. Claim gains only with fewer repeat corrections, intact checks and independent reviews, no observed quality loss and no increase in total team cost. Credit savings require comparable billing evidence across Stories.
7. **Would portable memory outperform a reviewed handoff?** Keep it optional. Before adoption compare with local memory and a brief handoff on two hosts for recall, isolation, correction, deletion after reconnect and repeated input. Keep private data local.

## Test setup changes

From the repository checkout, use Python 3.11+, Git, GitHub CLI and a standalone `codex` on `PATH` with native app-server, plugin and hook support. Install `uv` for the Graphify tests and provide Python 3.12 or allow uv to download it. The suite needs network access to GitHub for Matt’s pinned marketplace and the RTK releases, and to PyPI for Graphify and its dependencies.

```bash
python3 -m unittest discover -s tests -v
```

The suite runs the installer and native CLI commands against disposable homes. Start fresh CLI and Desktop sessions pointed at the selected home to verify that startup loads the installed guidance, Matt appears in `/plugins`, and the reviewed `/hooks` entry filters an ordinary command. Use a fresh session to connect newly installed or changed MCP registrations.

## On-demand Graphify

Use `rg` for an exact lookup. For a cross-module relationship, the authorized writer checks the project's ignore rules and adds any necessary exclusions to `.graphifyignore`. With [uv](https://docs.astral.sh/uv/getting-started/installation/) available, run:

```bash
python3 "${CODEX_HOME:-$HOME/.codex}/workflow/prepare-graph.py" /absolute/worktree
```

The first preparation installs the reviewed Graphify CLI and MCP in the user's uv tool installation if absent. Use `python3 setup.py --enable graphify` to register the MCP server and set `UV_TOOL_BIN_DIR` during setup to select or change the bin location. Ordinary updates and graph preparation reuse the directory recorded with the matching native MCP command. With a custom or remote server that has no matching local bin registration, select a separate uv tool directory and bin for local preparation. [Graphify 0.9.131](https://pypi.org/project/graphifyy/0.9.131/)

Upgrade an existing tool installation deliberately. Close Graphify clients and use `uv tool list --show-paths` to confirm the previous `graphifyy` version and check that both launchers in the selected bin resolve into the listed environment. The previously reviewed pins were 0.9.112 and 0.9.129. If the bin or environment is shared or unfamiliar, keep it and select separate `UV_TOOL_DIR` and `UV_TOOL_BIN_DIR` locations. For a recognized installation, use the same directories to run `uv tool install --python 3.12 'graphifyy[mcp]==0.9.131'`, then check `uv tool list --show-paths` again and reopen clients. Setup and preparation leave version changes to the operator. To recover the previous setup, retain its guidance and restore its previous uv pin in the matching tool environment. Version 0.9.112 is affected by the Graphify advisory fixed in 0.9.115. [Graphify advisory](https://github.com/Graphify-Labs/graphify/security/advisories/GHSA-g6c9-j4vm-mwq4) · [uv tool storage](https://docs.astral.sh/uv/reference/storage/)

Preparation uses local code-only extraction and the worktree's exclusions and disables Graphify’s automatic refresh of agent instructions. Run it again after relevant source changes.

The command refuses worktrees inside or containing the selected or default Codex Home, including a home that is itself a Git root. It refreshes output recorded by this helper in the same worktree. If the output predates the guard, contains links, or its generated files have been replaced or edited, leave it in place and use direct source inspection.

After an extraction failure, correct the reported problem and rerun preparation. If an interruption left unrecognized partial output, inspect it and move the entire `graphify-out` directory to a private location outside the worktree before rebuilding. Keep that copy until you have accounted for its contents.

The writer and read-only helpers can query `graphify-out/graph.json` through the registered MCP with `project_path` set to the absolute worktree root. If MCP discovery preceded the first installation, read-only helpers can use direct inspection until a fresh session connects the registered server. The writer can put the selected Graphify bin on PATH and query immediately with `GRAPHIFY_NO_AUTO_REFRESH=1 graphify path "From" "To" --graph /absolute/worktree/graphify-out/graph.json`. This CLI query updates Graphify’s local query timestamp. The global default graph path must remain absent. Verify consequential answers against source.

## Private tool credentials

Ordinary setup is keyless. If you want an optional credential for a shared tool, preview and select the missing private file explicitly, or answer yes to the extra private-file question in `--configure`.

Optional private-file creation for tools and images needs Linux `O_TMPFILE` support on the destination filesystem and access to `/proc/self/fd`. Setup publishes the complete example only if the destination is still absent. If the host lacks support, run ordinary setup and use a private editor to create only the missing file from its example. Use an owner-only directory (`0700`) and file (`0600`) before adding credentials. Preserve existing files and links.

```bash
python3 setup.py --dry-run --create-private tools
python3 setup.py --create-private tools
python3 setup.py --status
```

This creates `$CODEX_HOME/.env` (default `~/.codex/.env`) with mode `0600` if absent, using the installed [general environment example](workflow/templates/.env.example). Fill only the entries you need in the private file with a local editor. Setup keeps an existing file or symbolic link and its target byte for byte. Add missing entries at the existing managed destination yourself. Reconcile broken links or non-regular destinations locally before retrying. Repeated setup, rollback and uninstall preserve this operator-managed file. Keep its values out of Git, portable configuration, shared backups and screenshots. Treat the example as public guidance and do not enter values there.

| Optional variable | Consumer and when needed | Verify |
| --- | --- | --- |
| `CONTEXT7_API_KEY` | Hosted Context7 MCP. Optional for authenticated access or higher limits. | Check `--status`, then make a documentation lookup in each intended client after restarting it. |

For authenticated Context7 access, set `CONTEXT7_API_KEY` in the private `.env` or supply it through your usual private environment manager. Codex CLI loads its selected home's `.env` at startup. For each client, make the variable available to its native process and set the environment **name** in the existing hosted server entry in `config.toml`:

```toml
[mcp_servers.context7]
url = "https://mcp.context7.com/mcp"
bearer_token_env_var = "CONTEXT7_API_KEY"
```

Keep custom server URLs, unrelated settings and working authentication choices. Only add the bearer-token reference when using the official endpoint and an API key. Anonymous access and native OAuth do not need that reference. [Codex environment loading](https://github.com/openai/codex/blob/main/codex-rs/arg0/src/lib.rs) · [Context7 authentication](https://context7.com/guides/codex-mcp-setup)

Status reports absent optional settings as `missing`, a recognized populated source as `configured`, and a literal file entry with owner-only permissions as `locally checked`. It will report richer environment files, invalid or ambiguous assignments and inaccessible targets as `unchecked`. Use your existing private editor or environment manager for these cases. Status does not contact the service or print values. Operational access is established by the actual lookup in the intended CLI or Desktop session. A missing optional service affects only work that needs it.

Codex uses native `codex login` or Desktop sign-in, and GitHub CLI uses its own `gh auth login` and `gh auth status`. Setup needs neither sign-in for installation. Graphify's shared preparation uses local code-only extraction and requires no provider key. Chrome DevTools MCP, RTK and Matt's plugin do not require provider keys for this setup. Keep authentication for specialist tools in their consuming projects. The general `.env` is visible to the native Codex process. Use provider image credentials through the separate [image workflow](workflow/image-generation.md).

## Private image settings

**Adding `OPENAI_API_KEY` to `$CODEX_HOME/.private/images.env` authorizes paid image requests by default.** Authorization persists across sessions for both tasks and Stories with no total spending cap. Set any restrictions before entering the key. An empty or missing key disables paid use. Native sign-in, shell variables and credentials in the general `.env` cannot enable it.

Native image generation works without a separate API key where the client supports it. From the reviewed setup checkout, select the same Codex Home as the client and preview or create the optional [image example](workflow/templates/images.env.example).

```bash
python3 setup.py --dry-run --create-private images
python3 setup.py --create-private images
python3 setup.py --status
python3 setup.py --image-preferences
```

You can repeat `--create-private` with `tools` or answer the two questions separately in `--configure`. Creation uses `$CODEX_HOME/.private/images.env` (default `~/.codex/.private/images.env`), directory mode `0700` and file mode `0600`. Keep that directory outside shared backups. Edit only the private file or its existing managed target. Use one literal assignment per name, adding missing entries from the example. Keep the directory, target and its parent owner-only. Reconcile broken links locally. Setup preserves existing files and links and never creates through a linked directory.

`--status` reports the local spending policy without revealing the key or numeric ceiling or contacting the API. `--image-preferences` prints validated preferences for the root orchestrator to use privately. A nonempty private key supplies each missing billing default below. Without one, paid selection stays disabled even if the file contains billing preferences. Explicit task constraints and stricter limits always apply.

| Preference | How root uses it |
| --- | --- |
| `IMAGE_ORDER` | Select `automatic`, `native-first` or `api-first` for eligible routes. |
| `IMAGE_PRIORITY` | Favor `quality`, `latency` or a `balanced` comparison. |
| `IMAGE_INTEGRATIONS` | Limit candidates to `native`, `api` or `native,api`. Check actual availability separately. |
| `IMAGE_MAX_PARALLEL` | Cap simultaneous image requests across workers with a positive integer. |
| `IMAGE_BILLING_SCOPE` | `both` (default) permits separate task and Story allowances. Limit eligibility to `task` or `story`, or disable spending with `none`. |
| `IMAGE_BUDGET_USD` | `unlimited` (default) or a total per task or Story including retries. Use plain USD with up to 12 whole and nine fractional digits. Zero disables paid use. |
| `IMAGE_SPENDING_AUTHORIZATION` | `persistent` (default) covers eligible image work across sessions. `manual` requires explicit approval of each task or Story and its total. |

The installed imagegen API helper and the direct Images API client use the selected project's `OPENAI_API_KEY`. Never put it in the general `.env`, shell environment, command arguments or chat. Never source the file. Follow the [image workflow](workflow/image-generation.md) and installed skill, verify the helper and its dependencies in a trusted Python environment and preview without a key.

The [direct client](workflow/image-generation.md#preview-the-direct-client) supports generation and raster-input edits with PNG, JPEG, WebP, editable SVG and animated GIF output where the model and project allow them. Run `python3 setup.py --image-preview --help` for options. A local preview checks settings and file paths without sending a request. Verify project access and inspect actual files separately.

Root opens [one shared image budget](workflow/image-generation.md#share-one-approved-allowance) per task or Story under the applicable authorization. Use `python3 setup.py --image-budget show ID` to check the private record. Each `--authorized-image ID ASSET ATTEMPT MAX_USD [direct] generate ...` or `edit` invocation can incur charges. Include `direct` for one Images API send without automatic retries. Omit it for the installed helper. Both reserve a finite upper bound including all possible sends, even with an unlimited total. The launcher isolates Python, supplies only the selected key and suppresses helper diagnostics. Root verifies the result and reconciles each charge before settling it. Returned token usage alone cannot confirm charges. A failure or cancellation can still cost money.

## Other integrations

Use `python3 setup.py --enable context7` to register hosted Context7. The [private credential guide](#private-tool-credentials) explains optional key and native authentication choices. In a fresh session in each client, make a documentation lookup with the library ID and version, and check the returned source tag before relying on an exact match. An unavailable optional service leaves unrelated tasks available. [Context7 for Codex](https://context7.com/guides/codex-mcp-setup)

For Chrome DevTools, install Node.js 24 LTS with npm and a supported Chrome browser, then run `python3 setup.py --enable chrome-devtools`. Setup registers 1.17.0 with a temporary headless profile and disables usage statistics, CrUX requests and Chrome DevTools MCP config discovery. Explicit selection also updates the previous 1.16.0 and 1.10.1 registrations when their bare `npx` launcher, flags and launch environment match the published setup. Use `--dry-run` with that selection to preview the change and `--rollback` to restore the previous registration. Verify a page snapshot in a fresh session using the returned page ID. `--check-updates` reads the configured package pin without launching the server. [Chrome DevTools MCP 1.17.0](https://github.com/ChromeDevTools/chrome-devtools-mcp/releases/tag/chrome-devtools-mcp-v1.17.0) · [Configuration](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/chrome-devtools-mcp-v1.17.0/docs/configuration.md)

Agent Browser is a separate, operator-managed choice for browser tasks using a CLI. Choose a version through the upstream install instructions, use a dedicated `--session` for the task, and close it when finished. Keep existing browser profiles, connection settings and third-party credentials private. [Agent Browser installation and commands](https://github.com/vercel-labs/agent-browser#installation)

The [optional Images API workflow](workflow/image-generation.md) requires an operator's provider and billing choice. Keep specialist MCPs in their consuming projects.

### Select a ChatGPT account manually

Setup leaves native sign-in alone. The optional [codex-multi-auth 2.27.1](https://github.com/ndycode/codex-multi-auth/blob/v2.27.1/docs/getting-started.md) can change the credential store, bind Desktop or install a launcher even on the first `--help`. Avoid its rotating wrappers and app launchers.

On Ubuntu, the CLI and Desktop trials each used one authorized account in a separate isolated Codex Home. Both clients showed the intended account and workspace before and after a task. Test selection and return to native sign-in separately for each client you use.

1. For each authorized account, workspace and client, use a separate private Ubuntu user or VM with a fresh Codex Home and no inherited credentials or routing overrides. Keep the home, manager backups and account details out of Git, logs and general-purpose backups.
2. Install with `npm install -g codex-multi-auth@2.27.1` in that isolated environment. In each private shell, set these opt-outs before **any** manager command.

   ```bash
   export CODEX_MULTI_AUTH_RUNTIME_ROTATION_PROXY=0 CODEX_MULTI_AUTH_APP_BIND=0
   export CODEX_MULTI_AUTH_APP_LAUNCHER_INSTALL=0 CODEX_MULTI_AUTH_ENFORCE_CLI_FILE_AUTH_STORE=0
   export CODEX_MULTI_AUTH_SYNC_CODEX_CLI=0
   ```

3. Confirm `codex-multi-auth --version` reports `2.27.1`. Run `codex-multi-auth --help` before signing in. Check that `multi-auth/first-run-setup.json` in the selected home reports `skipped` for `appBind`, `launcher` and `authStore`. Stop on an unexpected version, missing evidence or any change to native configuration, sign-in or launchers.
4. Only if private file storage is acceptable, set [native login restrictions](https://learn.chatgpt.com/docs/config-file/config-reference) at the top level of that home’s `config.toml`. Use `cli_auth_credentials_store = "file"`, `forced_login_method = "chatgpt"` and `forced_chatgpt_workspace_id` set to the intended workspace UUID as a quoted string.
5. Stop on any warning during login or selection, even if the command exits successfully. Run `codex-multi-auth login`, choose **Open Browser** and sign in to the intended account and workspace. Answer `n` to **Add another account?** and press `q` to exit the dashboard.
6. Verify the sole entry with `codex-multi-auth list`. To write its credentials to this home only, run `CODEX_MULTI_AUTH_SYNC_CODEX_CLI=1 codex-multi-auth switch 1`.
7. For CLI, check `codex login status`, then open the official `codex`. For the separate Desktop trial, fully quit the app and start the official client in its own isolated session. Verify the home, account and workspace in the client before and after a harmless local check. Stop if any are wrong or hidden. Leave the selection unchanged throughout the task, including on expiration or rate limits.
8. Quit the client and leave the isolated session. Reopen the ordinary official client in the original environment and confirm its original account and workspace. Never copy credentials back.

## Use the workflow

Use a direct fix for a small change, a bounded ticket for agreed work, or a Story for work that needs a specification and coordinated tickets. Follow the consuming project's rules and agreed verification commands. Test meaningful behavior at the agreed public boundary, observe the regression fail, then verify the fix. For a Story, integrate verified tickets in dependency order, review the integrated revision independently for standards and specification, and carry the same PR through any approved QA amendments and delivery. [Workflow and phase guides](workflow/README.md)

Paste the prompt that fits your starting point. Replace angle-bracketed text with your project details.

**Small fix**

```text
Fix <observed behavior> in <file or symbol>. The expected result is <result>. Run <existing focused check>.
```

For a bounded ticket with agreed scope and commit authorization, you can invoke `$mattpocock-skills:implement` with its URL.

**Idea to spec and tickets**

```text
Use $mattpocock-skills:grill-with-docs to explore <idea>. When we agree on the design, use $mattpocock-skills:to-spec. After I approve the spec, use $mattpocock-skills:to-tickets and show me the proposed tickets before publishing.
```

**Implement or resume an approved spec**

```text
Use $mattpocock-skills:implement-spec for <approved spec URL>. Continue from its tickets, current branch and PR if work is already underway.
```

The [one-PR contract](workflow/execute.md) covers implementation. For a resumed task, follow [recovery](workflow/recover.md) to identify the current phase and next action.

When a Story needs original artwork, choose an eligible route and give any generation-only worker a named staging destination. Continue independent tickets while the owner waits for the selected assets. [Image generation](workflow/image-generation.md) · [Artwork grants](workflow/execute.md#delegate-a-collection-of-assets)

- For an existing project's Matt conventions or a first-time setup, see [project compatibility](workflow/project-check.md).
- For the current phase, see the [workflow index](workflow/README.md). The [glossary](GLOSSARY.md) defines roles and terms, and the [cleanup decision](docs/adr/0001-clean-up-task-files-at-workflow-transitions.md) records why cleanup follows task transitions.
