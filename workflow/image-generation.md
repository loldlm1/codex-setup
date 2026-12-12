# Optional Images API workflow

Setup ships this guide with the API inactive. The operator can choose the API and billing project for a task or record a standing choice in private local instructions. Keep Codex's own sign-in separate. Follow the installed imagegen skill, the task's authorization, and the agreed generation budget.

## Preview a request

Use a synthetic prompt and the installed skill's helper for a non-billable preflight. This example clears inherited API settings, prints the request payload and produces no image. It checks local argument handling. Live key validity, billing and model access require separate authorization.

```bash
image_cli="${CODEX_HOME:-$HOME/.codex}/skills/.system/imagegen/scripts/image_gen.py"
env -u OPENAI_API_KEY -u OPENAI_BASE_URL \
  python3 "$image_cli" generate --prompt 'A blue square' --dry-run
```

## Use a privately selected API project

For an authorized live request, use the installed skill's model and dependency instructions. Supply the selected project key only to the image subprocess. If you keep it in a local dotenv file, keep it outside version control and shared backups with a user-owned private directory (0700) and file (0600). Validate that the file holds only a nonempty `OPENAI_API_KEY` assignment, then load it as data in the subprocess. Keep credential values out of chat, logs, shell tracing, command arguments and startup profiles.

Select model, quality and dimensions for the request and verify support in the installed helper and API. Clear inherited API key and endpoint settings before loading a separately selected project key. Use the official endpoint for an OpenAI project key. Billing and budgets belong to the operator's selected project. [OpenAI Images API](https://developers.openai.com/api/docs/guides/image-generation) · [API-key configuration](https://developers.openai.com/api/docs/libraries)
