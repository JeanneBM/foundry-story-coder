# Configuration reference

[![Offline tests](https://github.com/JeanneBM/foundry-story-coder/actions/workflows/ci.yml/badge.svg)](https://github.com/JeanneBM/foundry-story-coder/actions/workflows/ci.yml)

Automate **Jira user story → changes in the target repository → a Codex model deployed in Microsoft Foundry → tests → draft pull request**.

The MVP targets small Python repositories. Its default `codex-api` adapter calls the deployed Codex model directly; optional `codex` and `claude` modes use their coding CLIs. You can try it without Jira: `stories/DEMO-1.yaml` supplies the same story data. CI does not call models. Foundry calls run only through the story implementation workflow, triggered manually or by a configured Jira event.

Status: **file-based MVP verified live with `codex-api` on 2026-12-03**. [Run 47181229025](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47181229025) created [PR #6](https://github.com/JeanneBM/foundry-story-coder/pull/6) as a draft after 10 candidate tests and 7 trusted acceptance tests passed. That PR is now merged; its final unit/container CI passed. Jira connectivity and successful optional CLI implementation remain unverified. See [validation evidence](../VALIDATION.md) for the run attempts and the separate PR CI status.

## Responsibilities

| Component | Responsibility |
| --- | --- |
| Jira Cloud | Story title, description, acceptance criteria, and repository identifier |
| GitHub Actions | Fetch the story, run the coding process, verify changes, and publish the PR |
| Codex Responses adapter | Supply source snapshots, validate generated file changes, and use test feedback for repairs |
| Optional coding CLIs | Inspect and edit the disposable workspace using CLI tools |
| Microsoft Foundry | Serve the deployed model and account for its usage |
| Reviewer | Check acceptance criteria and decide whether to merge |

```mermaid
flowchart TD
  J["Jira: story and repository"] --> W["GitHub Actions"]
  Y["Story fixture"] --> W
  W --> A["Codex source-to-files adapter"]
  A <--> F["Model in Microsoft Foundry"]
  A --> T["Containerized tests"]
  T -->|"Failure: up to 2 repairs"| A
  T -->|"Success"| P["Draft pull request"]
```

The direct API adapter parses and validates file changes on the trusted orchestrator; it gives the model no tools, shell, or credentials in its prompt. The optional Codex CLI runs under a dedicated unprivileged account with its native workspace sandbox. Claude Code runs in a container. Foundry serves the model. This implementation does not provision a Foundry Agent Service agent or require a separate planning model or orchestration agent.

## First run without Jira

1. Use this repository, or copy its workflow and automation into another Python project.
2. Add a new, unimplemented story YAML file under `stories/`, using `stories/DEMO-1.yaml` as a format reference, and merge it into the default branch (`main` in this repository) before starting implementation. Merge any prerequisite code there as well. DEMO-1 is already implemented on `main`; another submission can spend tokens on completed work. Set the exact target `OWNER/REPO`; the orchestrator rejects stories targeting a different repository.
3. Deploy the chosen model in Foundry: Claude for Claude Code, or an Azure OpenAI model supporting the Responses API for Codex. Configure the **deployment name**, rather than an arbitrary model catalog name.
4. Add the settings below under GitHub → Settings → Secrets and variables → Actions.
5. Under Settings → Actions → General, enable **Allow GitHub Actions to create and approve pull requests** if disabled. The workflow itself only creates draft PRs; it does not approve or merge them.
6. In Actions, run **User story to pull request with Foundry** with `source=file`, the path to your new story, and `engine=codex-api`. Select the default branch (`main` here) as the run branch. Runs from another branch skip implementation and publication: the default-branch guard keeps access to credentials restricted to trusted workflow code. The built-in publisher also targets the default branch.

The example story adds a percentage discount to `src/shop.py`; the original baseline has no discount support. After merging its implementation, use a new story for the next live run. Offline smoke tests always use the frozen pre-story project under `automation_tests/fixtures/baseline/`, independently of the current application.

### GitHub secrets

| Name | Value |
| --- | --- |
| `FOUNDRY_API_KEY` | Key for the Foundry/Azure OpenAI resource serving the selected agent |
| `JIRA_EMAIL` | Jira service account email; needed only when connecting Jira |
| `JIRA_API_TOKEN` | API token for that account; needed only when connecting Jira |

Set `FOUNDRY_API_KEY` for a shared resource, or set `FOUNDRY_CLAUDE_API_KEY` and `FOUNDRY_CODEX_API_KEY` for separate resources. An engine-specific key takes precedence. The trusted API client uses the selected model credential for authentication. CLI modes forward that credential to their isolated coding process.

### GitHub variables

| Name | Claude Code | Codex API / CLI |
| --- | --- | --- |
| `FOUNDRY_RESOURCE` | Resource name only, for example `my-foundry` | Unused |
| `FOUNDRY_CLAUDE_DEPLOYMENT` | Claude deployment name | Unused |
| `FOUNDRY_OPENAI_BASE_URL` | Unused | `https://RESOURCE.openai.azure.com/openai/v1` |
| `FOUNDRY_CODEX_DEPLOYMENT` | Unused | Deployment name compatible with Codex and the Responses API |

The Claude adapter sets `CLAUDE_CODE_USE_FOUNDRY=1` and the Foundry authentication and model variables. The Codex CLI adapter configures the `azure` provider, `wire_api="responses"`, and the Azure endpoint. Neither adapter configures a fallback to the direct Anthropic or OpenAI API.

Claude availability depends on the region and subscription type. Check deployment availability and quotas in your Foundry resource. Deployments from other projects are not assumed to be available here.

## Connect Jira Cloud

The adapter reads stories through REST `GET /rest/api/3/issue/{key}` and supports descriptions in Atlassian Document Format. It does not update issue status or post comments.

Create two text fields:

| Jira field | Example | GitHub variable containing the field ID |
| --- | --- | --- |
| GitHub repository | `JeanneBM/example` | `JIRA_REPOSITORY_FIELD=customfield_12345` |
| Acceptance criteria | One testable criterion per line | `JIRA_ACCEPTANCE_FIELD=customfield_12346` |

Add `JIRA_BASE_URL=https://YOUR_TENANT.atlassian.net` and the service account secrets. The account must have permission to read the story. This adapter targets Jira Cloud; Jira Data Center may require different authentication and API handling.

Start with a manual workflow run using `source=jira` and `story=APP-123`.

For automatic execution, configure a Jira Automation rule: transition the story to the agreed ready status → **Send web request**:

```text
POST https://api.github.com/repos/OWNER/REPO/dispatches
Authorization: Bearer <GitHub token stored as a rule secret>
Accept: application/vnd.github+json
Content-Type: application/json
```

```json
{
  "event_type": "jira-story-ready",
  "client_payload": {"story_key": "{{issue.key}}"}
}
```

Use a GitHub App token or a token restricted to the target repository with the permissions required for repository dispatch. The webhook carries neither the prompt nor Foundry credentials: the workflow fetches the current story from Jira. Automatic dispatch uses the GitHub variable `STORY_CODING_ENGINE=codex-api`, `codex`, or `claude`, defaulting to `codex-api`. Manual runs let you choose any of these engines.

For multiple repositories, install the workflow in each repository and route the Jira rule to the repository identified by the story field. This starter handles one target repository per run and does not include a central cross-repository router.

## Execution and MVP limits

- Codex uses its native Linux workspace sandbox under the dedicated `foundry-coder` account, which has no sudo or Docker permissions. ACLs grant access only to the temporary candidate tree. A credential-free probe checks workspace read/write access and rejects a write to the account home before any model call. No unrestricted sandbox fallback is used.
- Story acceptance tests under `acceptance/STORY-KEY/` run from a separate read-only mount. A failed configured suite blocks PR publication.
- Existing tests must pass first. A failing baseline stops execution before any model call.
- One initial implementation and up to two repairs based on test results. CLI coding sessions have an eight-minute timeout; Claude also has a 20-turn limit. Direct API calls use a 90-second network timeout. These limits bound execution, not the monetary cost.
- Changes are restricted to `.py` files under `src/` and `tests/`. Existing tests must remain unchanged, and a new test file is required. File deletion is disabled.
- Coding receives only the selected model credential. GitHub and Jira tokens are excluded. Claude runs in a read-only container with file tools only. Codex runs as a separate user with the `workspace-write` sandbox; a sandbox failure stops execution. Candidate tests remain in a separate read-only container.
- Tests run in a separate container without network access, credentials, or write access to the code. Empty test suites and skipped tests do not pass the gate.
- A separate job with write permissions revalidates the change bundle and its base commit, then publishes a new branch and draft PR. It does not execute generated code.
- PRs are not automatically merged or deployed. Passing tests do not independently establish that all business acceptance criteria are satisfied.

This starter supports small Python projects using standard-library `unittest`, without installing application dependencies. Other stacks require a trusted test image, a test runner, and changes to the file allowlist.

Each successful run creates a separate PR. Avoid resubmitting a story while its previous PR remains open. The workflow serializes work within a repository; GitHub concurrency is not a durable queue for an arbitrary number of events.

If implementation and verification pass but draft creation fails because Actions cannot create pull requests, enable the repository setting above and rerun **only the failed `publish` job**. It reuses the verified bundle without model inference. Do not start a fresh implementation just to retry publication. The bundle must still exist (seven-day artifact retention). Our demo recovered this way; see [validation evidence](../VALIDATION.md).

A PR created with `GITHUB_TOKEN` may not trigger ordinary PR/push workflows. Candidate tests already run in the implementation job. If branch protection requires separate checks, publish with a GitHub App token and configure the required checks.

Base images and actions currently use tags. Pin them to approved digests/SHAs before organizational deployment. CLI versions are pinned in `automation/Dockerfile` and `automation/setup-codex-runtime.sh`. The first live integration run must verify them against the chosen deployment and the runner's sandbox.

## Default direct Codex adapter

Use `engine=codex-api` with the existing `FOUNDRY_OPENAI_BASE_URL`,
`FOUNDRY_CODEX_DEPLOYMENT`, and `FOUNDRY_CODEX_API_KEY` settings. It uses the same
Codex model deployment as the CLI. This mode does not install or launch Codex CLI.

Each request contains the story, Python source/test snapshots, the names of the
protected baseline tests, project guidance, and the last 4000 characters of test
feedback. The model returns strict JSON containing complete changed file contents.
It has no execution tools. The trusted orchestrator validates the complete change
set before writing into the disposable candidate. Path escapes, duplicate paths,
file/directory conflicts, non-Python destinations, and changes to baseline tests
are rejected. Existing baseline tests remain protected across repair attempts;
tests generated in an earlier attempt may be corrected.

| Bound | Value |
| --- | --- |
| Full encoded request JSON | At most 32,000 UTF-8 bytes; rejected before inference if larger |
| Generated output per request | At most 4096 tokens, including reasoning |
| Requests per workflow run | At most 3: initial implementation plus two test-driven repairs |
| Automatic HTTP retries / redirects | None |
| Generated response body | At most 100,000 bytes |

Provider failures, incomplete responses, refusals, malformed results, and blocked
requirements stop the run; they are not automatically retried. A failed test suite
may trigger the next bounded repair request. These limits are recorded in `run.json`.
They bound API traffic and generation, not a currency spending limit.

The existing Docker regression and trusted acceptance tests, bundle validation,
and separate publishing job apply to this mode too. Candidate code never runs in
the credential-bearing API client. Raw model output and test logs are excluded
from artifacts; verified source changes and sanitized usage/status are retained.

The optional `codex` mode still uses the CLI and its profile below. Its live
implementation has not succeeded, so the first MVP run should select `codex-api`.

## Explicit Codex tool profile

The pinned Codex CLI resolves tool capabilities from model metadata. A custom Azure
deployment name such as `story-coder-codex` does not match a bundled model entry.
In CLI 0.155.1, fallback metadata sets `apply_patch_tool_type=null`, and the tool
registry omits `apply_patch`. Requiring edits through that tool while restricting
shell use to inspection leaves the agent without the requested editing path.

`setup-codex-runtime.sh` now generates a catalog entry for the configured deployment
name from `automation/codex-model-profile.json`, installs it read-only under
`/opt/foundry-codex/model-catalog.json`, and configures `model_catalog_json` explicitly.
The profile enables the freeform patch tool and uses concise coding instructions.
It is an MVP text-coding profile tested with the configured GPT-5.1 Codex Mini
integration, not a complete upstream model catalog. Review the profile and repeat
the protocol check when changing the model or CLI version.

The native adapter rejects a missing profile before calling the model. The profile
does not change `workspace-write`, approval policy, file allowlists, test isolation,
or the separate publisher.

CI exercises the actual pinned CLI against a local deterministic Responses server:
the old fallback omits the patch tool, while the explicit profile advertises it
and applies a fixed patch in the native sandbox. It uses synthetic credentials
and makes zero model calls. This checks tool wiring; it does not demonstrate a
model's ability to implement a story.

Source: pinned CLI [fallback metadata](https://github.com/openai/codex/blob/rust-v0.155.1/codex-rs/models-manager/src/model_info.rs)
and [tool registration](https://github.com/openai/codex/blob/rust-v0.155.1/codex-rs/core/src/tools/spec_plan.rs).

## Diagnose provider access before another coding run

A `rate_limited` CLI classification does not establish whether the provider rejected
tokens per minute, requests per minute, account quota, or shared service capacity.
The original failing runs did not retain the provider response. Increasing the
configured quota alone is not evidence that the underlying problem is resolved.

The `Diagnose Foundry access` workflow is manual and uses the existing Codex
endpoint, deployment variable, and API key secret. Its default `live_probe=false`
mode prints a request preview and makes **zero network requests**:

```bash
gh workflow run diagnose-foundry.yml --repo JeanneBM/foundry-story-coder \
  --ref main -f live_probe=false
```

To inspect the provider response, explicitly choose `live_probe=true`:

```bash
gh workflow run diagnose-foundry.yml --repo JeanneBM/foundry-story-coder \
  --ref main -f live_probe=true
```

Live diagnostics sends **one billable request** with the fixed input `Reply with OK.`,
no tools or repository files, `store=false`, and at most **32 output tokens**, including
reasoning tokens. It has no automatic retries and follows no redirects. It does not
install Codex, run a coding agent, modify files, or publish a PR. The same script can
be previewed locally with `python automation/foundry_diagnostics.py`; `--live` opts
into the single request when the configured Foundry environment variables are present.

The `foundry-diagnostics` artifact contains only HTTP status, fixed failure categories,
allowlisted provider error codes, numeric rate limit/retry headers, and reported token
counts. Raw response/error text, generated text, and credentials are excluded.
A 200 response marked `incomplete` still verifies connectivity: the small output
budget may finish before the model produces text. A passing probe does not establish
that a full Codex tool loop or story-to-PR implementation works.

Interpretation:

| Diagnostic result | Next investigation |
| --- | --- |
| `token_rate_limit` / `request_rate_limit` | Compare effective response headers with configured TPM/RPM; honor the retry interval |
| `service_capacity` | Shared provider capacity; a larger quota may not resolve it |
| `quota_or_billing` | Check subscription/account access or spending restrictions |
| `throttling_unspecified` | Evidence is insufficient to identify the kind of 429 |
| `authentication_failed` / `access_denied` | Check the selected key and resource access |
| `invalid_request` | Check model/request compatibility before changing quota |
| HTTP 200 | Test the CLI separately; a tiny request may pass where a larger agent request fails |

New coding runs also retain sanitized CLI failure metadata and completed-turn usage
when the CLI supplies it. Missing usage is unknown, not zero consumption. These are
diagnostic counters, not a billing ledger or a hard spending cap. The full coding
workflow still allows up to three eight-minute sessions; throughput limits and timeouts
are not currency limits.

References: [Azure rate-limit headers](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/quota)
and [Azure 429 causes](https://learn.microsoft.com/en-us/microsoft-cloud/dev/dev-proxy/concepts/azure-openai-429-token-rate-limit).

## Development checks

```bash
python -m pip install -r automation/requirements.txt
python -m unittest discover -s automation_tests -v
python -m unittest discover -s tests -v
GITHUB_REPOSITORY=JeanneBM/foundry-story-coder \
  python automation/story_coder.py validate --story stories/DEMO-1.yaml
```

Orchestration unit tests mock the CLIs, Jira adapter, and containers. The additional `container-smoke` job builds both real coding CLIs and checks their versions, verifies the real native Codex sandbox without credentials, then exercises implementation, testing, and bundle application with deterministic stand-ins in real containers. None of these checks calls a model, connects to Jira, or publishes a PR. Results are available in [GitHub Actions](https://github.com/JeanneBM/foundry-story-coder/actions).

## Provider documentation

- [Claude Code on Microsoft Foundry](https://code.claude.com/docs/en/microsoft-foundry)
- [Configure Claude Code with Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/configure-claude-code)
- [Codex with Azure OpenAI in Foundry](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/codex)
- [Claude Code CLI reference](https://code.claude.com/docs/en/cli-reference)
- [Jira Cloud: get issue](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/#api-rest-api-3-issue-issueidorkey-get)
- [GitHub: repository dispatch](https://docs.github.com/en/rest/repos/repos#create-a-repository-dispatch-event)
