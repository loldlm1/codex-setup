# Choose and verify artwork

Start with the intended medium. Follow the installed imagegen skill, explicit task constraints and the approved budget. Native generation, where available in the intended client, uses Codex access without a separate API key. Keep Codex sign-in separate from provider API billing.

## Match the brief

- **Original imagery.** Use creative generation for scenes, textures, illustrations and branding concepts, including artwork inside a code-built interface. Carry one brief and permitted references through the set. Specify what stays constant (palette, light, framing, scale and clear space) and what varies. Compare concepts together and reuse the selected direction as a reference where supported.
- **Precise construction.** Edit the source directly for existing SVGs, diagrams and extensions of an established icon set. For new editable artwork, use direct SVG generation when the approved route supports it or reconstruct editable paths and type deterministically when that meets the brief. Wrapping a bitmap in SVG leaves it a bitmap.
- **Production.** Use suitable CPU or GPU tools for geometry, typesetting, repeatable rendering, conversion and optimization. Keep original editable sources intact. Export derivatives separately and place selected sources and production files at their agreed destinations.

## Select an eligible route

Root records the required operation, format, dimensions, references, quality and latency needs, and explicit route constraints. Include only routes that can be used within the task's authorization and the installed skill's modes. For precise construction prefer deterministic tools when they meet the brief. For creative work compare eligible native and API routes in the order selected by the operator's private settings.

| `IMAGE_ORDER` | Preference among eligible creative routes |
| --- | --- |
| `automatic` (default) | Prefer the most suitable current API model if compatible evidence establishes a material advantage for this brief. Otherwise favor native generation. |
| `native-first` | Prefer native generation. |
| `api-first` | Prefer the most suitable eligible API model. |

Explicit task instructions, supported modes, `IMAGE_INTEGRATIONS` and stricter limits apply to all three orders. An API route needs applicable spending authority, an allowed billing scope, a sufficiently funded reservation and actual support. Consider the host's `IMAGE_PRIORITY` (`balanced`, `quality` or `latency`). Compare evidence from suitable current models and choose for the actual brief. Without verified comparative evidence, use native creativity by default when eligible. Include an alternative only when it preserves the brief and is authorized.

### Check spending authority

**A nonempty `OPENAI_API_KEY` in `$CODEX_HOME/.private/images.env` authorizes unlimited paid image requests for tasks and Stories by default.** This includes existing key-only files. Set restrictions before entering the key. Each explicit setting overrides its own default. Native sign-in, ambient variables and the general `.env` cannot activate this policy.

- `IMAGE_SPENDING_AUTHORIZATION=persistent` covers eligible image work across tasks, Stories and sessions without another prompt. With `manual`, obtain explicit approval for this task or Story and its total before opening its allowance.
- `IMAGE_BILLING_SCOPE=both` allows separate `task` and `story` allowances. Set `task` or `story` to permit only one kind of work. `IMAGE_BUDGET_USD=unlimited` removes the total cap. A positive amount caps each allowance including retries.
- A missing private key, `IMAGE_BILLING_SCOPE=none`, a zero budget or `IMAGE_INTEGRATIONS=native` disables paid requests. A task prohibition always wins. Never open an allowance or send a request for prohibited work. A lower task ceiling applies even when the host permits unlimited spending.

### Qualify capabilities

Check current primary documentation for the [native image workflow](https://learn.chatgpt.com/docs/image-generation), [Images API operations and formats](https://developers.openai.com/api/docs/guides/image-generation) and [API pricing](https://developers.openai.com/api/docs/pricing). Check the intended CLI or Desktop tool and the installed skill/helper; support in a service may precede support in a local client. Record the route, operation, provider/model, relevant client/skill identity, supported output format, project access if applicable, cost estimate including input and output and any extra model charges, latency and brief-relevant quality evidence. Reuse compatible observations according to [readiness](readiness.md).

Use the actual native tool's availability and compatible prior successful operation to establish access. For API access, distinguish missing or unchecked key settings, locally checked configuration and operational access in the selected billing project. A dry run or accepted model name establishes local request construction only. It establishes neither project access nor comparative image quality. Use qualified observations from a compatible task where available. If operational or comparative evidence is missing, record it as unknown. An approved bounded trial can gather missing evidence under its own reservation. Synthetic checks make zero live requests and establish policy and export handling only.

Qualify the installed helper and the [direct Images API client](#preview-the-direct-client) separately. Some helpers reject SVG, GIF or recent settings. Try the local direct preview before ruling out the requested format. An API project can still lack access to a model, SVG author selection or the GIF preview. Never count a helper success as evidence for another client or operation. If no approved route delivers editable vectors, consider deterministic reconstruction only when it meets the original brief.

### Apply observations to one request

Use the installed `workflow/image_route.py` decision aid with a small nonsecret JSON record for the brief. It evaluates root's supplied observations and produces a proposed route, preferred route, reasons for rejected routes, estimated cost or unknown, and a pending result if none qualify. It makes no requests, grants no authority and reserves no money. Record the reasoning and the final outcome in the ticket or handoff. The aid expects one selected candidate per integration, chosen from root's current comparison.

For example, the following **synthetic** input describes a creative editable SVG brief and two simulated available routes. The approved alternatives are listed explicitly. For each actual candidate, set `available` to true only with operational evidence in the intended context, `formats` to the formats qualified for this operation, and `suitable` to true when evidence meets the brief. Record the actual model if known. Missing or unknown availability and suitability make that candidate ineligible. List the host priorities under which a material API advantage has been established in `verified_advantage`. The empty list means no verified advantage. `estimated_cost_usd` is a positive decimal string representing the complete request's estimated charge (or null when unknown). `remaining_budget_usd` is the available amount within root's authorized scope after all other charges and reservations. Add `explicit_route` when the task requires a particular route. An approved `deterministic` alternative uses the same `available`, `formats` and `suitable` observations.

```json
{
  "kind": "creative",
  "operation": "generate",
  "format": "svg",
  "approved_routes": ["native", "api"],
  "billing_scope": "story",
  "remaining_budget_usd": "unlimited",
  "routes": {
    "native": {"available": true, "formats": ["svg"], "suitable": true},
    "api": {
      "available": true,
      "formats": ["svg"],
      "suitable": true,
      "key_configured": true,
      "model": "synthetic-vector",
      "client": "direct",
      "preview": {
        "operation": "generate",
        "settings": {"model": "synthetic-vector", "output_format": "svg", "n": 1, "size": "auto"},
        "project_access": "unchecked"
      },
      "project_access": true,
      "estimated_cost_usd": "0.10",
      "verified_advantage": ["balanced", "quality"]
    }
  }
}
```

Use `scope` and `remaining_budget_usd` from [the shared allowance](#share-one-approved-allowance) for `billing_scope` and `remaining_budget_usd`. Only use `"unlimited"` for an uncapped total. On a host restricted to `task` or `story`, the decision aid requires a matching `billing_scope` to infer persistent authorization. Include `"api_authorized": false` when paid use is forbidden, even under persistent authorization. In manual mode use `"api_authorized": true` only after approval. Keep the approved routes and key check current. The brief records root's decision and the launcher independently validates the private policy and allowance before each reservation.

For `client: "direct"`, copy the nonsecret preview into the API candidate. Keep paths private. The decision aid checks the preview operation, model and output format against the proposed request. Set the separate API candidate’s `project_access` to true only with operational evidence in that project for these settings. A local preview alone leaves this route ineligible.

For a qualified installed helper, use `client: "helper"` and its actual observations. Older briefs can omit `client` and retain the helper checks. Any other explicit value rules out the API route. Re-evaluate the brief when changing clients. Preserve explicit settings and remove any alternatives that cannot meet them.

Save the input as a task-owned file, replacing synthetic observations with applicable evidence for a real brief. Use the reviewed setup checkout that supplied the installed guidance. In a separate installation use its absolute path for `setup_checkout`, and set `image_home` to the same Codex Home as the intended client. In a co-located installation the two paths coincide. Use a private shell without tracing. Read `--status` for key readiness, and pass only validated preferences to the aid, never the private file or credentials. If preference reading fails, resolve that error first.

```bash
# Set setup_checkout to the retained reviewed setup checkout.
# Set brief_file to the nonsecret task-owned JSON brief.
image_home="${CODEX_HOME:-$HOME/.codex}"
CODEX_HOME="$image_home" python3 "$setup_checkout/setup.py" --status
image_preferences=$(CODEX_HOME="$image_home" python3 "$setup_checkout/setup.py" --image-preferences) &&
  printf '%s\n' "$image_preferences" |
    python3 "$image_home/workflow/image_route.py" "$brief_file" --preferences-stdin
```

Exit 0 proposes a route, 1 means the requested deliverable remains pending and 2 means the input could not be evaluated. Route defaults are automatic, balanced, and native and API as candidates subject to verified availability. The example selects API with the default private key policy. Without a private key it selects native. Native-first also selects native. If the chosen client lacks SVG support, remove SVG from that candidate's formats and it becomes ineligible even with API-first. If the native route also lacks support, the original deliverable stays pending unless an approved alternative satisfies it. Before execution, revalidate the task grant, actual client and any budget or resource reservation.

## Use the privately selected API project

Only the image credential process reads `$CODEX_HOME/.private/images.env`. Set the key and private preferences in the local file or existing managed destination, with owner-only permissions. Each recognized setting uses one literal assignment per name, as in the [image example](templates/images.env.example). Never source the file or place its values in a shared `.env`, shell profile, command arguments, chat or debug output. For setup, follow the Private image settings section of `README.md` in the reviewed checkout. API usage is billed separately from Codex native generation.

Preview the installed helper without credentials using a synthetic prompt and the intended options. This tests local argument handling and produces no image. Check the actual environment and dependencies using the same trusted Python interpreter as the authorized launcher.

```bash
image_cli="$image_home/skills/.system/imagegen/scripts/image_gen.py"
image_python="$(command -v python3)"
env -i "$image_python" -I "$image_cli" generate --model "$selected_model" \
  --prompt 'A blue square' --output-format "$selected_format" --dry-run
```

### Preview the direct client

The reviewed checkout provides a Python standard-library client for [generation](https://developers.openai.com/api/reference/resources/images/methods/generate) and [edits](https://developers.openai.com/api/reference/resources/images/methods/edit). Check both references and the [current guide](https://developers.openai.com/api/docs/guides/image-generation) when choosing settings. Select an explicit model for this request. A persistent model pin is unnecessary.

Start with the deliverable and apply `IMAGE_PRIORITY` to the remaining choices. For example, compare current Flare models for rapid concepts or Sunburst models for precise revisions. Confirm availability, output quality, latency and the total cost for the brief. These are candidates, never automatic upgrades. For balanced work choose the least expensive settings supported by evidence that they meet the quality and delivery targets. Respect explicit quality, access, moderation and timing requirements throughout.

These examples worked in live generation trials with the direct client. They leave model selection open for each brief. Reuse a result only when the project, client, operation, models and relevant settings still match. Qualify edits separately. If evidence is missing, preview first. Before a live trial, check that persistent authorization covers it or obtain any needed manual approval. Reserve the full estimated maximum and [inspect the output](#inspect-before-handoff).

| Brief | Image model (`--model`) | Generation options |
| --- | --- | --- |
| Editable mark | `gpt-image-2.6-sunburst` | `--output-format svg --size 1024x1024 --quality high --complexity high --svg-model gpt-6.3-astra --svg-reasoning-effort medium` |
| Looping animation | `gpt-image-2.6-sunburst` | `--output-format gif --size 512x512 --quality high --complexity high --frame-count 9 --frame-duration-ms 200` |
| Progressive illustration | `gpt-image-2.6-sunburst` | `--output-format png --size 1024x1024 --quality xhigh --complexity medium --background transparent --stream --partial-images 2` |
| Landscape proofs | `gpt-image-2.6-flare` | `--output-format jpeg --size 1536x864 --quality medium --complexity low --n 2 --output-compression 85 --background opaque --moderation auto` |
| Transparent web asset | `gpt-image-2.6-flare` | `--output-format webp --size 1024x1024 --quality max --complexity high --background transparent --output-compression 88` |

Preview without a key, a budget or a network request. For SVG, set `selected_model` to the image model that renders the reference and `author_model` to the model that writes the vector artwork. Set `asset_brief` to an approved UTF-8 prompt file and `asset_output` to a new name ending in `.svg` in an existing task-owned staging directory. Check whether the project allows author selection. The example assumes it does. If disabled, skip the `direct_args+=` line in Bash to omit the entire `svg` object.

```bash
direct_args=(generate --model "$selected_model" --prompt-file "$asset_brief"
  --out "$asset_output" --output-format svg --size 1024x1024 --quality high --complexity high)
direct_args+=(--svg-model "$author_model" --svg-reasoning-effort medium)
CODEX_HOME="$image_home" "$image_python" "$setup_checkout/setup.py" --image-preview "${direct_args[@]}"
```

The preview shows resolved settings, output names and unchecked project access. Inspect it before dispatch. Run `python3 setup.py --image-preview --help` for all flags. Use `--prompt` only for synthetic nonsecret text. For an edit, replace `generate` with `edit --image "$source_image"`. Repeat `--image` for up to 16 approved local PNG, JPEG or WebP references. Each base64 data URL must fit 20 MiB. The client sends `store: false` for JSON edits. Preserve originals and assign separate outputs.

- **Rendering.** Quality accepts `auto`, `low`, `medium`, `high`, and on supporting models `xhigh` and `max`. Compare the time and cost of higher settings. Independent `--complexity low|medium|high` controls planning on supported models. Favor low for a focused edit, high for detailed composition. Use `--moderation auto` by default. Only select `low` within the task's constraints.
- **Dimensions and count.** Use `--size auto` or `WIDTHxHEIGHT`. For supported stills, use multiples of 16, up to 3840 per edge, 655,360–8,294,400 pixels and at most 3:1 in either direction. Verify custom size support. `--orientation square|portrait|landscape` resolves auto to 1024×1024, 1024×1536 or 1536×1024, or checks an explicit size. `--n` accepts 1–10. Multiple outputs use `name-1.ext`, `name-2.ext` and so on.
- **Raster.** PNG is the default. Match the filename suffix to the format. Only JPEG and WebP allow `--output-compression 0` through `100`. Background can be `auto` or `opaque`. Transparency requires PNG or WebP and model support. This client streams a single raster still. Use `--stream` and optionally `--partial-images 0` through `3`. Reserve all potential `name-partial-1.ext` and subsequent names even if fewer previews arrive. Deliver only the completed image.
- **SVG.** Use one output and omit streaming and compression. Quality controls the rendered reference. When author selection is enabled, supply `--svg-model` for `svg.model`. Optionally add `--svg-reasoning-effort` at a supported level (`none`, `minimal`, `low`, `medium`, `high`, `xhigh` or `max`). A live HTTP 400 with `missing_required_parameter` for `svg.model` means this request requires an author. Stop, verify project support and preview the corrected settings. Reconcile the attempt and confirm authorization before any retry. Authoring has separate token usage. A reported author that differs from the selected author model blocks publication. A dated snapshot of the requested alias qualifies.
- **GIF.** Use 2–16 frames and 20–2000 ms per frame, rounded to 10 ms. Defaults are 9 and 200 respectively. Omit streaming and compression. Check project preview access and model limits for frame dimensions, frame count and total pixels across animations. Prefer auto size when unconstrained. Verify total duration and motion across the loop. A local check can enforce multiples of 16 but cannot establish a project's pixel allowance.

## Share one approved allowance

Only root opens and settles a budget. Keep one stable ID for the entire approved task or Story, including root's direct requests, workers, retries and resumed sessions. Give each authorized caller that ID, the same reviewed checkout and Codex Home, an asset ID, a unique attempt ID and a request ceiling. Grants draw from the shared balance. Never open a replacement budget or use a second home to bypass a hold. Roles and approval are enforced by the workflow. The launcher coordinates cooperating processes on one host. It cannot police a different home, direct provider calls or a false cost estimate.

Use the absolute trusted `image_python` from the preview. Root runs `--image-budget open task|story ID [LIMIT_USD [MAX_PARALLEL]]` once. Choose the actual scope, `task` or `story`. In persistent mode omit the total to use the private ceiling unless the task sets a lower one. In manual mode supply the explicitly approved total. The total may be `unlimited` only if both task and host allow it. The optional parallel cap defaults to the host setting (one if absent). Choose nonsecret IDs of up to 64 letters, digits, underscores and dashes, starting with a letter or digit. Enter plain USD amounts with up to 12 whole and nine fractional digits.

These examples show a Story under persistent authorization and a separate task with a smaller limit. Use your actual IDs and approved amounts.

```bash
CODEX_HOME="$image_home" "$image_python" "$setup_checkout/setup.py" --image-budget open story checkout
CODEX_HOME="$image_home" "$image_python" "$setup_checkout/setup.py" --image-budget show checkout
CODEX_HOME="$image_home" "$image_python" "$setup_checkout/setup.py" --image-budget open task logo 0.80 1
```

Check `remaining_budget_usd` for route selection. Before each launch, establish a conservative upper bound for **the entire invocation** using the approved model, quality, size, number of outputs, input costs and all possible sends. Verify the installed helper and SDK. For example, a helper using `OpenAI()` can incur [two automatic retries](https://github.com/openai/openai-python#retries) on some errors. At a hypothetical maximum of $0.10 per send, allow $0.30 for three possible sends. If retries are forbidden or the total cannot be bounded within approval, leave that route pending.

**Billable direct request.** Within the current grant, use the exact previewed options. Check the original inputs again. Include every animation, edit input, potential streaming partial and SVG author charge in the approved finite maximum. Use the actual IDs and upper bound in this example. The launcher reserves before one HTTPS POST to `api.openai.com`. It follows no redirects and performs no automatic retries.

```bash
CODEX_HOME="$image_home" "$image_python" "$setup_checkout/setup.py" --authorized-image \
  "$budget_id" "$asset_id" "$attempt_id" "$maximum_usd" direct "${direct_args[@]}"
```

**Billable installed helper.** For one authorized request, supply the upper bound and the same options checked in the preview. The launcher rechecks eligibility and available slots, then reserves the maximum under a shared lock before passing the key to the helper. It clears inherited endpoint and project settings and suppresses helper diagnostics. Use the approved input and output paths.

```bash
CODEX_HOME="$image_home" "$image_python" "$setup_checkout/setup.py" --authorized-image \
  checkout day day-1 0.30 generate --model "$selected_model" --output-format "$selected_format" \
  --prompt-file "$asset_brief" --out "$asset_output"
```

For a supported edit, use `edit --image "$source_image"` with the other approved inputs and options. For native generation, use the supported built-in tool and move/copy the selected result into the assigned output destination under the skill's save-path policy. Count all image work against the tightest applicable parallel limit. Both API clients share the same active slots and reservations in this home. Root must also account for native and other tools and route any paid work through the same accounting before dispatch.

**Recovery and settlement.** Run `--image-budget show ID` after dispatch and on resume. It reports the recorded authorization, original limits, confirmed spend, outstanding reservations, remaining funds and each attempt. With an unlimited total, `remaining_budget_usd` stays `"unlimited"` while the journal continues to track finite reservations and charges. A live API subprocess holds its slot even if its launcher dies. An inactive process or missing output proves nothing about billing.

Check current `--status`, `--image-preferences` and task restrictions before further work. Removing the key, disabling paid use or lowering the host ceiling below the recorded total blocks new launches. You can still inspect the allowance and settle prior charges. Switching to `manual` blocks use of a persistent allowance until root obtains explicit approval for its original total and runs `--image-budget approve ID LIMIT_USD`. This keeps all attempts, charges and limits intact. Reconcile any incompatible settings with the operator and keep affected spending on hold.

When available, a direct attempt’s `evidence` includes HTTP status, returned model, count, format, settings, `usage` and separate `svg_usage`. Successful HTTP status alone cannot establish delivery. Treat omitted fields as unknown. For HTTP 4xx or 5xx, the launcher reports only recognized `error.type`, `error.code` and `error.param` values alongside the status. It discards provider messages and request IDs. Check the named setting against the [API reference](https://developers.openai.com/api/reference/resources/images/methods/generate) and [error codes](https://developers.openai.com/api/docs/guides/error-codes). A status alone cannot establish which setting or project permission caused a rejection.

Use current posted rates and observed tokens to refine estimates. Count reasoning and detail fields only once within their respective totals. Include any extra partial-image charges. The Images endpoints document token usage without guaranteeing a dollar amount. The launcher records a returned `cost_usd` as unconfirmed `reported_cost_usd` when it fits the journal's precision of up to 12 whole and nine fractional digits. Only root can settle the verified final charge. Neither estimates nor usage release funds.

A null `actual_usd` holds the entire maximum and blocks a retry of the same asset. Keep the private journal and lock files in `$CODEX_HOME/.private` intact across recovery. If records are missing, ambiguous or incomplete, stop dependent spending and reconcile with root.

Check output ownership, termination and the provider's final charge across all sends. Only when confirmed, root records `--image-budget settle ID ATTEMPT success|failed|rejected|cancelled ACTUAL_USD` once. For example, a confirmed $0.09 charge on a successful request releases $0.21 from the reservation.

```bash
CODEX_HOME="$image_home" "$image_python" "$setup_checkout/setup.py" --image-budget settle checkout day-1 success 0.09
CODEX_HOME="$image_home" "$image_python" "$setup_checkout/setup.py" --image-budget show checkout
```

Use zero only with affirmative evidence of no charge. If the cost remains unknown, leave it reserved. Record any greater actual charge in full, stop paid work and recheck the bound and authorization. Retry only after reconciliation with a fresh attempt ID and the original budget and asset IDs. Report a shared failure once to root with the affected IDs, usage or unknowns and next action. Use only a permitted fallback meeting the same brief. Otherwise keep the affected asset pending and continue independent work.

## Inspect before handoff

The direct client checks response metadata, file structures, raster dimensions, requested alpha support, animation timing and a conservative static SVG subset. It preserves accepted bytes in new owner-only files. Active content, embedded raster substitutes and external SVG resources fail checks. Treat files as untrusted until reviewed. A failed launch can leave partials or some files in staging. Reconcile ownership and inspect the whole set before import.

Render each required variant at its delivery dimensions and in the target layout at actual display sizes. Compare against references and adjacent assets. Check text verbatim, font rendering, contrast, crops, edge clipping, alignment and visual consistency. Inspect transparency on contrasting backgrounds. For vectors inspect the viewBox, dimensions, paths, groups, labels and dependencies as well as the rendered result. Preserve editable vector content, reject embedded raster substitutes where editable paths are required and recheck after optimization or import.

If a capability is unavailable or an output fails inspection, keep the same checks. Use only an approved alternative that meets the brief. A placeholder cannot satisfy an original illustration request. Leave only the unmet asset pending, explain what would unblock it and continue independent work.

Report the route and any change, model if observed, result and selected files, checks run, limitations and relevant usage or cost. Mark unknowns explicitly. Keep credentials and private inputs out of the report.
