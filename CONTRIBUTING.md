# Contributing

For setup problems, use the project's issue tracker. Include your Ubuntu and tool versions, the setup revision, the command you ran, the expected result and the observed result. Include the relevant version and status lines from `python3 setup.py --status` with private paths and account details removed. Use the private channel for vulnerabilities. [Security policy](SECURITY.md)

For changes, open a focused pull request with the scope, behavior affected and commands you actually ran. Describe the failing and passing checks for a behavior fix. Add a changelog entry when a change affects users and record material design decisions in the existing decision directory. Keep examples synthetic and use your own material or supply its license and required notices. [Workflow](workflow/README.md) · [Changelog](CHANGELOG.md) · [Architecture decisions](docs/adr/)

## Verify locally

Use Ubuntu 26.04 LTS x86-64 with Git, Python 3.11 or later, GitHub CLI and the official standalone Codex CLI on PATH. From a Git checkout outside Codex Home, run these checks to verify local prerequisites, installer preflight and native guidance discovery.

```bash
python3 setup.py --check
python3 -m unittest discover -s tests -v \
  -k test_check_verifies_local_tools_without_sign_in_or_a_home \
  -k test_startup_checks_current_guidance_and_application_precedence
git diff --check
```

The checks use temporary homes and work without sign-in, private services, CI or paid requests. For changes to installation or integrations, follow the full local test instructions and report any live client checks you could not run. [Full local suite and prerequisites](README.md#test-setup-changes)

## Review the distribution

The repository's Git ignore rules allow the portable installer, workflow, documentation, starter kits and tests. They exclude untracked runtime state from staging. Review the exact committed paths for any candidate export, including tracked paths that match the ignore rules. Run these commands from a checkout at the candidate revision.

```bash
git ls-tree -r --name-only HEAD
git ls-files --cached --ignored --exclude-standard
```

The second command should produce no output. Check the first list and file contents for credentials, runtime or recovery state, internal references, retained historical fixtures and material that lacks redistribution rights. Check the license and third-party notices. Use `git archive` on the reviewed commit to transfer its tree to an independent local repository. Leave the source repository's Git history and account configuration outside the export. [Git ignore rules](.gitignore) · [MIT license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
