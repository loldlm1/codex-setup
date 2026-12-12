# ChatGPT Project starter kit

Kit version: 1.7.0

Use one Project per application. The kit is optional, works before a repository exists, and requires no Codex installation. Its version is independent of the Codex setup and the application.

## Install or update

1. Create or open the application’s Project. To keep its context within the Project, select project-only memory when available. [Projects in ChatGPT](https://help.openai.com/en/articles/10169521-projects-in-chatgpt)
2. Paste [PROJECT_INSTRUCTIONS.md](PROJECT_INSTRUCTIONS.md) into Project settings → Instructions. Keep application instructions and approvals that still apply.
3. Upload [ENGINEERING_PLAYBOOK.md](ENGINEERING_PLAYBOOK.md) to Sources and remove the previous playbook edition. Keep the application’s decisions and its preparation ZIP if it remains compatible.
4. For a new Project, paste [NEW_PROJECT_KICKOFF.md](NEW_PROJECT_KICKOFF.md) as the first message. For existing approved work, follow the recovery path. If discovery is still in progress, resume it with the existing decisions.
5. Keep this guide and the kickoff prompt for future reference.

## Choose an execution mode

The application owner can approve `chat-sequential` in the conversation or local instructions. You can use this message:

> I approve `chat-sequential` for this application. Record this choice and reuse it while it applies. Preserve delivery authorizations and any independent review requirement.

With that approval, one coordinator implements and performs Standards and Spec self-reviews on the same revision. If independence is required, bring in a separate reviewer. `native` follows the Codex CLI or Desktop contract, including applicable independent reviews. Connect GitHub when the work needs it and grant access to the application repository. See the playbook, §§9–10, for capability and authorization checks.

## Resume a Story

Open a chat in the same Project and say “Continue the current Story.” The standing instructions guide recovery without the kickoff prompt. Start from the existing Story and PR, approvals, baseline, and current SHA. Preserve any accessible local changes before restoring or syncing. If lost edits were never captured in the repository or ZIP, locate another copy before attempting recovery.

Run a representative check on the recovered revision. Reuse a compatible ZIP from Sources if the environment needs restoring. If a required capability is missing, block the dependent step and leave the revision, blocker, and next action in the Story or PR. See the playbook, §§8.4 and 10.

## Prepare for offline work as needed

Try the existing environment and resources first. If a connected host can provide missing dependencies, the chat prepares one helper for that host and a self-contained ZIP per application and profile. The helper specifies the command, prerequisites, profile, and ZIP SHA-256, and rehearses offline restore. Upload only the application ZIP to Sources and keep the previous one until restore and execution are verified in Chat (§8). Exclude secrets, real data, and installed dependency directories. Privileged installation and external execution require their own authorization.

Edition 1.7.0 provides the same workflow in English and Spanish. When upgrading, keep the application’s approved hosting, tools, version numbering, and checks.
