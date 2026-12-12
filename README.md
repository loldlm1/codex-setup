# Codex setup with Matt Pocock's skills

This project installs shared engineering guidance for Codex CLI and Desktop and integrates Matt Pocock's skills through the native plugin marketplace. It is an independent community project, unaffiliated with OpenAI or Matt Pocock. Keep the source checkout separate from Codex Home, where Codex stores your local settings, sign-in and sessions.

The source checkout carries the canonical setup version, compatibility rules, and upgrade guidance. [VERSION](VERSION) · [Changelog](CHANGELOG.md)

[Contributing and support](CONTRIBUTING.md) · [Private security reporting](SECURITY.md) · [MIT license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

## Install or update

On Ubuntu 26.04 LTS x86-64, install Git, Python 3.11 or later, the [GitHub CLI](https://cli.github.com/) and the official standalone [Codex CLI](https://developers.openai.com/codex/cli/). Start in a reviewed Git checkout outside Codex Home. Installation needs network access to GitHub for Matt’s plugin and RTK. Before applying changes, close Codex clients, editors and all other writers to the selected home and checkout. A process holding an open file can still write after setup’s final check.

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

You can upgrade directly from 1.0.0. For an existing separate installation, run the commands above from the reviewed 2.0.0 checkout. For a legacy installation where Codex Home is itself the checkout, review and fast-forward it there before running setup. Review [the migration procedure](#migrate-a-co-located-checkout) when moving this checkout outside Codex Home.

When run from a separate checkout, setup installs the shared instructions, merges local guidance against its last installed version, and reports overlapping edits with the paths to reconcile. A locally deleted file stays absent. If upstream also changed it, setup reports the paths to restore it or accept its deletion. When upstream retires an installed guide, setup removes an unchanged copy. If you edited the retired guide, move your local copy to a private location and retry. If guidance changes during setup, close the editor, reconcile the reported paths and retry.

In both layouts, setup verifies Matt's marketplace checkout and installed plugin files against the reviewed revision. It uses the [reviewed tool pins](installer/pins.py) to verify the RTK OSS archive and executable before installing into `~/.local/bin`. Setup reuses an exact copy of the current executable and upgrades a recognized previous release in that user bin, saving the previous executable under `.codex-setup/previous-rtk/`. If setup reports a conflict, reconcile the executable on your PATH before retrying. Update a shared or system RTK through its original installation channel. Setup generates the hook using RTK's native Codex initializer and preserves custom handlers and existing native trust settings.

Sign in with `codex login` when you are ready to use Codex. In a fresh session in each client you use, review the RTK command through native `/hooks` before enabling it. Check that Codex loads the installed instructions and that Matt appears in `/plugins`. Use `rtk bypass git status --short` when you need exact Git output.

### Inspect the applied release

Run the read-only status command from a setup checkout that includes it. It selects the home through `CODEX_HOME` or defaults to `~/.codex`.

```bash
python3 setup.py --status
```

Status shows the current checkout’s version, commit and tracked portable changes alongside the corresponding values from the home’s last successful setup. A checkout can move ahead while the recorded installation stays at its previous revision. An attempt marked `in progress or incomplete` has started and has yet to record success. Wait for a running installer to exit before retrying or restoring a backup.

After setup completes, status lists local guidance edits and deletions. A Git-backed home compares its working guidance with its own HEAD. A separate home compares the installed files with the source guidance from its last successful setup. During a partial update, the guidance comparison is `unknown`. Private settings, sessions, memories, and unrelated files stay outside these checks. Older receipts show `unknown` for evidence they did not record. A home without a valid receipt reports its last successful version and commit as `unknown`. The recovery backup includes the receipt in `.codex-setup/`. [Recover an interrupted or failed update](#recover-an-interrupted-or-failed-update)

Run `python3 setup.py --check-updates` to compare installed versions with reviewed pins and public upstream releases. It includes Graphify as listed by uv and the Chrome DevTools MCP pin in the local registration. Matt's default branch revision also appears because the published version label can stay the same between commits. The command reports `unknown` when it cannot identify a version or reach the public metadata. It leaves the installation untouched. Ordinary setup applies the reviewed pins without looking up latest releases. Update the standalone [Codex CLI](https://learn.chatgpt.com/docs/cli#quickstart) or [GitHub CLI](https://github.com/cli/cli#installation) through its official installation channel.

## ChatGPT Project starter kit

The optional kit is versioned independently of Codex setup. Copy one four-file edition from the source checkout or download its four Markdown files.

- [English setup guide](chat-project/en/README_START_HERE.md) in `chat-project/en/`
- [Guía de instalación en español](chat-project/README_START_HERE.md) in `chat-project/`

Each edition includes Project Instructions, an Engineering Playbook, and a kickoff prompt. Use the kickoff for a new application, even before a repository exists. Resume approved work from the existing Story and PR. The application owner can explicitly select `chat-sequential`. [Chat Project profile](workflow/chat-project.md)

## Migrate a co-located checkout

Use this procedure only to move Git outside Codex Home. Review and apply the repository's [Git ignore rules](.gitignore) in the legacy checkout before staging. Run `git add --dry-run -- .` there and review diffs for tracked files that may contain local guidance. Add a specific ignore exception when you introduce a portable source path outside the existing rules.

Preview the relocation with `python3 setup.py --dry-run --migrate`.

Close clients, editors and Git writers. Run `python3 setup.py --migrate` from a separate reviewed checkout with the same origin and common history. Never point a private checkout at an unrelated public repository. Ordinary setup from a separate checkout stops before changing a Git-backed home. Setup verifies the original refs, revision, index, working edits and history connectivity in a private sibling `<CODEX_HOME>.setup-checkout` before moving the original Git metadata to `<CODEX_HOME>.setup-recovery/git`. The sibling opens at the exact legacy revision, including local commits, staged and unstaged tracked edits. Use it to continue or reconcile that work with the newer setup checkout. Review intended untracked development files in the home and move them individually. Untracked data, including ignored replacements after staged deletions, sign-in, sessions and private profiles stay in place. Setup refuses a destination collision, unrelated origin/history, linked Git worktrees and external object stores.

Use [rollback](#recover-an-interrupted-or-failed-update) to restore the prior guidance and reattach the original Git metadata. Keep the sibling checkout and recovery directory in place. After an interruption, rerun `python3 setup.py --migrate` from the same revision. If Git has already moved, setup checks the original metadata and sibling identities before resuming. Before detaching the live `.git`, setup checks the published directory identities against its migration record and rechecks the origin, common history and tracked edits. If it reports a collision, leave the live `.git` in place and move each existing sibling destination into a new empty private directory, retaining its original name and contents. Rerun setup and compare the retained copies before retiring them. Keep the recovered checkout and backup until their history, edits and consumers have been accounted for under the [cleanup procedure](workflow/execute.md#clean-up-task-files).

Setup replaces a native MCP entry that points to the former home's Graphify launcher, removes the retired workflow registration, and retains private options on continuing servers. Setup replaces the legacy Context7 helper with an environment header for `CONTEXT7_API_KEY`. If the helper uses a saved key at `~/.local/state/codex/context7/api-key`, setup stops before changing the registration. Make the saved credential available through a private environment variable to both clients, set `bearer_token_env_var` to that variable’s name under `[mcp_servers.context7]`, and remove `http_headers_helper` before retrying. Keep any existing environment header for `CONTEXT7_API_KEY`. It recognizes the former published Codex/RTK wrapper by its exact contents. Inspect any remaining historical launchers and the marked shell profile block before retiring them. Preserve the active home and a shared user bin still needed by other commands. Leave retired provider profiles and credentials in place until you choose to migrate or remove them.

## Recover an interrupted or failed update

Close all writers, including editors and Git clients, before updating or rolling back. Setup keeps private recovery records in `.codex-setup/` under the selected home. Each change records the previous release, affected guidance and baselines, recognized settings, RTK hook changes, launcher changes and owned tool upgrades. It stores only the changed portions of guidance. Keep this directory private and retain the chain while any installation depends on it. If setup cannot safely record prior options, reconcile those settings first.

Check `python3 setup.py --status`. After an interruption, retry the same setup command from the reviewed checkout. Use the same options and tool locations. A fresh setup can resume its permission choices while only setup files and unchanged guidance are present. If you edit a guide or add other files, setup preserves the home's permission settings, including absent keys. If a configuration file appears as Codex starts, review it and retry setup.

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

Answer these seven questions in the existing upgrade PR. For each answer, include the source and its publication date when available, the date checked, the applicable client and version, the local result or evidence gap, and the decision. Reuse applicable evidence, retest affected behavior, and run the existing project gates. [Test setup changes](#test-setup-changes)

1. **What current official evidence supports the change?** Start with this calendar quarter to date, then earlier in the year, newest relevant evidence first. Prefer OpenAI for Codex and Matt for his plugin. Use relevant research to frame hypotheses and cite the governing version of an older standard when it applies.
2. **Is the pinned Matt plugin compatible with our workflow?** Verify the upstream commit, installed files, and enabled state. Replay the affected behavior and its authorization boundary in the intended client.
3. **Do Identity and Soul earn their startup cost?** Use the current user-owned files and their loading and recovery behavior as the baseline. For a user-approved revision, compare candor, respect for scope, handoff quality, and cost per completion. [Identity](workflow/IDENTITY.md) · [Soul](workflow/SOUL.md)
4. **Which MCPs, tools, and plugins help on real tasks?** Check affected integrations on representative work, including what they cost and which results they preserve. Assess specialist tools in their consuming projects.
5. **What is the smallest maintainable change?** Add code for a recurring job that existing tools or concise guidance cannot handle reliably. Record which files, dependencies, and always-loaded instructions the change adds or retires.
6. **Do ticket agents improve this class of work?** Compare optional delegation on completed tasks, coordination, retries, cost, and defects caught. Preserve required reviewer independence and revisit the comparison after a relevant model, plugin, or workflow change.
7. **Would portable memory outperform a reviewed handoff?** Keep memory optional. Compare a future candidate with native local memory and a short reviewed handoff on two independent hosts. Check correct recall, project isolation, correction, deletion after reconnect, and how often the user repeats context. Keep private stores and credentials local.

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

The first preparation installs the reviewed Graphify CLI and MCP in the user's uv tool installation if absent. Use `python3 setup.py --enable graphify` to register the MCP server and set `UV_TOOL_BIN_DIR` during setup to select or change the bin location. Ordinary updates and graph preparation reuse the directory recorded with the matching native MCP command. With a custom or remote server that has no matching local bin registration, select a separate uv tool directory and bin for local preparation. [Graphify 0.9.129](https://pypi.org/project/graphifyy/0.9.129/)

Upgrade an existing tool installation deliberately. Close Graphify clients and use `uv tool list --show-paths` to confirm that the previous `graphifyy` package is version 0.9.112 and both launchers in the selected bin resolve into that listed environment. If the bin or environment is shared or unfamiliar, keep it and select separate `UV_TOOL_DIR` and `UV_TOOL_BIN_DIR` locations. For a recognized installation, use the same uv tool and bin directories to run `uv tool install --python 3.12 'graphifyy[mcp]==0.9.129'`, then check `uv tool list --show-paths` again and reopen clients. Setup and preparation keep an existing version in place until the operator changes it. To recover the previous setup, retain its guidance and restore its previous uv pin in the matching tool environment. The earlier pin is affected by the Graphify advisory fixed in 0.9.115. [Graphify advisory](https://github.com/Graphify-Labs/graphify/security/advisories/GHSA-g6c9-j4vm-mwq4) · [uv tool storage](https://docs.astral.sh/uv/reference/storage/)

Preparation uses local code-only extraction and the worktree's exclusions and disables Graphify’s automatic refresh of agent instructions. Run it again after relevant source changes.

The command refuses worktrees inside or containing the selected or default Codex Home, including a home that is itself a Git root. It refreshes output recorded by this helper in the same worktree. If the output predates the guard, contains links, or its generated files have been replaced or edited, leave it in place and use direct source inspection.

After an extraction failure, correct the reported problem and rerun preparation. If an interruption left unrecognized partial output, inspect it and move the entire `graphify-out` directory to a private location outside the worktree before rebuilding. Keep that copy until you have accounted for its contents.

The writer and read-only helpers can query `graphify-out/graph.json` through the registered MCP with `project_path` set to the absolute worktree root. If MCP discovery preceded the first installation, read-only helpers can use direct inspection until a fresh session connects the registered server. The writer can put the selected Graphify bin on PATH and query immediately with `GRAPHIFY_NO_AUTO_REFRESH=1 graphify path "From" "To" --graph /absolute/worktree/graphify-out/graph.json`. This CLI query updates Graphify’s local query timestamp. The global default graph path must remain absent. Verify consequential answers against source.

## Other integrations

Use `python3 setup.py --enable context7` to register hosted Context7. Supply any optional key through a private environment registration. In a fresh session in each client, make a documentation lookup with the library ID and version, and check the returned source tag before relying on an exact match. An unavailable optional service leaves unrelated tasks available. [Context7 for Codex](https://context7.com/guides/codex-mcp-setup)

For Chrome DevTools, install Node.js 24 LTS with npm and a supported Chrome browser, then run `python3 setup.py --enable chrome-devtools`. Setup registers 1.16.0 with a temporary headless profile and disables usage statistics, CrUX requests and Chrome DevTools MCP config discovery. Explicit selection also updates the exact former `npx` registration with its reviewed flags. Setup leaves custom launchers, flags and launch environments for the operator to manage. Verify a page snapshot in a fresh session using the returned page ID. `--check-updates` reads the registered `npx` pin separately from the installed version, which requires checking a running server. [Chrome DevTools MCP 1.16.0](https://github.com/ChromeDevTools/chrome-devtools-mcp/releases/tag/chrome-devtools-mcp-v1.16.0) · [Configuration](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/chrome-devtools-mcp-v1.16.0/docs/configuration.md)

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

- For an existing project's Matt conventions or a first-time setup, see [project compatibility](workflow/project-check.md).
- For the current phase, see the [workflow index](workflow/README.md). The [glossary](GLOSSARY.md) defines roles and terms, and the [cleanup decision](docs/adr/0001-clean-up-task-files-at-workflow-transitions.md) records why cleanup follows task transitions.
