# Foundry Story Coder

[![CI](https://github.com/JeanneBM/foundry-story-coder/actions/workflows/ci.yml/badge.svg)](https://github.com/JeanneBM/foundry-story-coder/actions/workflows/ci.yml)

Turn a user story into a tested draft pull request using a **Codex model deployed in Microsoft Foundry**. The default MVP adapter calls the Responses API directly with source snapshots and validates the returned file changes. Optional Codex CLI and Claude Code adapters are also included.

## MVP workflow

1. Read the story from Jira Cloud or a version-controlled YAML file.
2. Check that the story targets this repository and that baseline tests pass.
3. Send the story and bounded source snapshots to the Codex deployment; validate the returned file changes before applying them to a disposable candidate.
4. Verify existing tests, new agent-written tests, and the story's trusted acceptance suite when one is present.
5. Give failing test results back to the coding agent for up to two repairs.
6. Revalidate the changes in a separate publishing job and create a draft PR.

The coding agent cannot edit existing regression tests, workflows, the orchestrator, or the trusted acceptance suite. Merging remains a review decision.

## Message and data flow

The default `codex-api` path uses these requests and responses. A manual run on
`main` starts the implementation job. Dashed arrows show optional Jira
integration, which has not been verified against a live Jira instance.

```mermaid
flowchart TD
    Y["Story YAML on main"]
    J["Jira Cloud and Automation"]
    I["GitHub Actions: implement"]
    F["Codex model in Microsoft Foundry"]
    T["Isolated Docker tests"]
    P["GitHub Actions: publish"]
    G["GitHub: draft PR for human review"]

    Y -->|"Read story, criteria and target repo"| I
    J -.->|"Optional trigger: repository_dispatch"| I
    I -.->|"Optional Jira REST: GET issue"| J
    J -.->|"Story, criteria and target repo"| I

    I -->|"Responses API: story, source and feedback"| F
    F -->|"Structured JSON file proposals"| I

    I -->|"Read-only code mount and test command"| T
    T -->|"Pass or fail, test counts and feedback"| I

    I -->|"Only after verification: verified-story artifact"| P
    P -->|"Revalidate bundle, push branch and create PR"| G
```

Baseline tests must pass before the first Foundry request. The implement job
validates model-proposed files before applying them to a disposable candidate.
Failed candidate checks feed the next request, with at most two repairs.
Only a verified bundle reaches the separate publish job. Tests run without
network access or credentials; merging the draft PR remains a human decision.

## Run the MVP

Configure one engine using [Configuration](docs/configuration.md), then open the
[implementation workflow](https://github.com/JeanneBM/foundry-story-coder/actions/workflows/story-to-pr.yml).

**DEMO-1 is already implemented on `main`. Choose a new, unimplemented story for
another live run.** The committed DEMO-1 story remains a reference and an offline
smoke-test fixture; submitting it again can spend tokens on completed work.

| Input | New implementation run |
| --- | --- |
| Source | `file` |
| Story | Path to a new story YAML file committed under `stories/` |
| Engine | `codex-api` |
| Branch | `main` (the repository default branch) |

Merge the new story YAML and any prerequisite code into `main` before starting
the workflow, then select `main` as the run branch. The workflow only runs from
the repository's default branch; selecting another branch skips implementation
and publication. This restriction keeps credential-bearing execution on reviewed
workflow code.

For Jira, configure the adapter, then use `source=jira` and an issue key, or the
`jira-story-ready` event. Live Jira connectivity has not been verified.

## Demonstration story

`DEMO-1` adds percentage discounts to an order-total function. Its trusted acceptance suite contains seven checks covering all five criteria: discount arithmetic, existing callers, empty orders, boundary discounts, invalid discounts, and negative prices.

The offline smoke suite uses a frozen pre-story application under
`automation_tests/fixtures/baseline/`, which must fail these checks even after the
real application implements the story. A successful implementation must pass them, preserve the existing tests, and add runnable regression tests. Acceptance tests live under `acceptance/DEMO-1/` and are mounted read-only outside the coding workspace.

Other stories may supply a suite under `acceptance/STORY-KEY/`. When none exists, the result records `acceptance_status=not_configured`; it does not claim independent acceptance coverage.

## Run outputs

| Output | Contents |
| --- | --- |
| `story-execution/run.json` | Execution state, stage history, coding sessions, verification counts, and sanitized failure classification |
| `verified-story/changes.json` | Verified file changes tied to the base commit |
| `verified-story/report.md` | PR description with verification results |
| Draft PR | Proposed implementation on a separate branch |

The default adapter permits at most three API requests, each capped at 4096 output tokens and 32 KB of request JSON. It has no automatic HTTP retries. These are request/token bounds, not a currency spending cap.

An unsuccessful implementation produces no publishable change bundle. Production publication rejects bundles marked as deterministic offline runs.

## Verification status

**A live file-story → Foundry Codex model → verified changes → automated draft PR flow succeeded on 2026-12-03.**

[Run 47181229025](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47181229025)
created [PR #6](https://github.com/JeanneBM/foundry-story-coder/pull/6)
as a draft authored by `github-actions[bot]`. It was subsequently merged into
`main` at commit `6a29d6198a41aabb378112b9e50438c5c02cc54f`. The `codex-api` adapter implemented `DEMO-1` in one
model request: 10 candidate tests and 7 trusted acceptance tests passed. Existing
regression tests were preserved. Reported usage was 977 input and 1004 output
tokens (1981 total).

The first run attempt stopped at baseline tests before inference. The second
generated and verified the code, but PR publication was blocked by the repository's
Actions PR-creation setting. After enabling that setting, only the publisher was
rerun; it reused the verified artifact without another model call.

This demonstrates one small Python story. Live Jira connectivity and successful
story implementation through the optional coding CLIs remain unverified. The
separate PR CI initially required approval, then exposed a smoke-test assumption
that the real application could never already satisfy the story. PR #6 also
includes a separately prepared fix using the frozen pre-story fixture. Its
[final PR CI](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47223621716)
passed. An intermittent stdout/stderr marker race was subsequently identified;
the runner now sends unittest output and success markers through stdout and
starts markers on a new line. The original model-generated code and tests are unchanged.

CI also exercises unit tests and deterministic container smoke checks without
model calls or cloud credentials. See [validation evidence](VALIDATION.md) for
the observed run, artifact IDs, limitations, and historical troubleshooting.
The [preserved live bundle](evidence/2026-12-03-live-demo/run.json) records the
verified result beyond the Actions artifact retention period.

All repository content is maintained in English.
