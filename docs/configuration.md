# Configuration reference

[![Offline tests](https://github.com/JeanneBM/foundry-story-coder/actions/workflows/ci.yml/badge.svg)](https://github.com/JeanneBM/foundry-story-coder/actions/workflows/ci.yml)

Automate **Jira user story → changes in the target repository → Claude Code or Codex with a model deployed in Microsoft Foundry → tests → draft pull request**.

The MVP targets Python repositories and includes CLI adapters for both coding agents. You can try it without Jira: `stories/DEMO-1.yaml` supplies the same story data. CI does not call models. Foundry calls run only through the story implementation workflow, triggered manually or by a configured Jira event.

Status: **MVP requiring Foundry configuration**. Tests with a deterministic stand-in verify orchestration. Integration with an actual model deployment requires a separate live run.

## Responsibilities

| Component | Responsibility |
| --- | --- |
| Jira Cloud | Story title, description, acceptance criteria, and repository identifier |
| GitHub Actions | Fetch the story, run the coding process, verify changes, and publish the PR |
| Claude Code / Codex CLI | Read code, implement changes, add tests, and fix failures |
| Microsoft Foundry | Serve the deployed model and account for its usage |
| Reviewer | Check acceptance criteria and decide whether to merge |

```mermaid
flowchart TD
  J["Jira: story and repository"] --> W["GitHub Actions"]
  Y["Story fixture"] --> W
  W --> A["Claude Code or Codex"]
  A <--> F["Model in Microsoft Foundry"]
  A --> T["Containerized tests"]
  T -->|"Failure: up to 2 repairs"| A
  T -->|"Success"| P["Draft pull request"]
```

Codex runs under a dedicated unprivileged account on a GitHub runner with its native workspace sandbox. Claude runs in a container. Foundry serves the model. This implementation does not provision a Foundry Agent Service agent or require a separate planning model or orchestration agent.

## First run without Jira

1. Use this repository, or copy its workflow and automation into another Python project.
2. The example `stories/DEMO-1.yaml` already targets `JeanneBM/foundry-story-coder`. For another project, set its exact `OWNER/REPO`. The orchestrator checks this value and rejects stories targeting another repository.
3. Deploy the chosen model in Foundry: Claude for Claude Code, or an Azure OpenAI model supporting the Responses API for Codex. Configure the **deployment name**, rather than an arbitrary model catalog name.
4. Add the settings below under GitHub → Settings → Secrets and variables → Actions.
5. Under Settings → Actions → General, allow GitHub Actions to create pull requests if this option is disabled.
6. In Actions, run **User story to pull request with Foundry** with `source=file`, `story=stories/DEMO-1.yaml`, and `engine=claude` or `codex`. Run it from the default branch.

The example story adds a percentage discount to `src/shop.py`. The baseline function intentionally has no discount support, giving the first run a real change to implement.

### GitHub secrets

| Name | Value |
| --- | --- |
| `FOUNDRY_API_KEY` | Key for the Foundry/Azure OpenAI resource serving the selected agent |
| `JIRA_EMAIL` | Jira service account email; needed only when connecting Jira |
| `JIRA_API_TOKEN` | API token for that account; needed only when connecting Jira |

Set `FOUNDRY_API_KEY` for a shared resource, or set `FOUNDRY_CLAUDE_API_KEY` and `FOUNDRY_CODEX_API_KEY` for separate resources. An engine-specific key takes precedence. The coding process can access its model credential.

### GitHub variables

| Name | Claude Code | Codex |
| --- | --- | --- |
| `FOUNDRY_RESOURCE` | Resource name only, for example `my-foundry` | Unused |
| `FOUNDRY_CLAUDE_DEPLOYMENT` | Claude deployment name | Unused |
| `FOUNDRY_OPENAI_BASE_URL` | Unused | `https://RESOURCE.openai.azure.com/openai/v1` |
| `FOUNDRY_CODEX_DEPLOYMENT` | Unused | Deployment name compatible with Codex and the Responses API |

The Claude adapter sets `CLAUDE_CODE_USE_FOUNDRY=1` and the Foundry authentication and model variables. The Codex adapter configures the `azure` provider, `wire_api="responses"`, and the Azure endpoint. Neither adapter configures a fallback to the direct Anthropic or OpenAI API.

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

Use a GitHub App token or a token restricted to the target repository with the permissions required for repository dispatch. The webhook carries neither the prompt nor Foundry credentials: the workflow fetches the current story from Jira. Automatic dispatch uses the GitHub variable `STORY_CODING_ENGINE=claude` or `codex`, defaulting to `codex`. Manual runs let you choose either engine.

For multiple repositories, install the workflow in each repository and route the Jira rule to the repository identified by the story field. This starter handles one target repository per run and does not include a central cross-repository router.

## Execution and MVP limits

- Codex uses its native Linux workspace sandbox under the dedicated `foundry-coder` account, which has no sudo or Docker permissions. ACLs grant access only to the temporary candidate tree. A credential-free probe checks workspace read/write access and rejects a write to the account home before any model call. No unrestricted sandbox fallback is used.
- Story acceptance tests under `acceptance/STORY-KEY/` run from a separate read-only mount. A failed configured suite blocks PR publication.
- Existing tests must pass first. A failing baseline stops execution before any model call.
- One initial implementation and up to two repairs based on test results. Each coding session has an eight-minute timeout; Claude also has a 20-turn limit. These limits bound execution, not the monetary cost.
- Changes are restricted to `.py` files under `src/` and `tests/`. Existing tests must remain unchanged, and a new test file is required. File deletion is disabled.
- Coding receives only the selected model credential. GitHub and Jira tokens are excluded. Claude runs in a read-only container with file tools only. Codex runs as a separate user with the `workspace-write` sandbox; a sandbox failure stops execution. Candidate tests remain in a separate read-only container.
- Tests run in a separate container without network access, credentials, or write access to the code. Empty test suites and skipped tests do not pass the gate.
- A separate job with write permissions revalidates the change bundle and its base commit, then publishes a new branch and draft PR. It does not execute generated code.
- PRs are not automatically merged or deployed. Passing tests do not independently establish that all business acceptance criteria are satisfied.

This starter supports small Python projects using standard-library `unittest`, without installing application dependencies. Other stacks require a trusted test image, a test runner, and changes to the file allowlist.

Each successful run creates a separate PR. Avoid resubmitting a story while its previous PR remains open. The workflow serializes work within a repository; GitHub concurrency is not a durable queue for an arbitrary number of events.

A PR created with `GITHUB_TOKEN` may not trigger ordinary PR/push workflows. Candidate tests already run in the implementation job. If branch protection requires separate checks, publish with a GitHub App token and configure the required checks.

Base images and actions currently use tags. Pin them to approved digests/SHAs before organizational deployment. CLI versions are pinned in `automation/Dockerfile` and `automation/setup-codex-runtime.sh`. The first live integration run must verify them against the chosen deployment and the runner's sandbox.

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
