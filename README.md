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

## Run the MVP

Configure one engine using the settings in [Configuration](docs/configuration.md), then open the [implementation workflow](https://github.com/JeanneBM/foundry-story-coder/actions/workflows/story-to-pr.yml).

| Input | First implementation run |
| --- | --- |
| Source | `file` |
| Story | `stories/DEMO-1.yaml` |
| Engine | `codex-api` |
| Branch | `main` |

The workflow calls the selected Foundry deployment, generates code, runs the checks, and creates the PR. For Jira, use `source=jira` and the issue key, or trigger it through `jira-story-ready`.

## Demonstration story

`DEMO-1` adds percentage discounts to an order-total function. Its trusted acceptance suite contains seven checks covering all five criteria: discount arithmetic, existing callers, empty orders, boundary discounts, invalid discounts, and negative prices.

The unchanged application must fail these checks. A successful implementation must pass them, preserve the existing tests, and add runnable regression tests. Acceptance tests live under `acceptance/DEMO-1/` and are mounted read-only outside the coding workspace.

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

CI runs unit tests and exercises the real container pipeline with deterministic coding stand-ins, including rejecting the unchanged application, checking both CLI adapters, and verifying the direct API adapter with a mocked transport. This is infrastructure verification, not a live model implementation.

A bounded live Responses probe succeeded with HTTP 200. Full Codex CLI runs have
returned `needs_clarification`, including the run after fixing its missing edit-tool
profile. The direct `codex-api` implementation is covered offline and awaits its
first live implementation run. A successful live story-to-PR implementation remains
unverified. Jira connectivity is separately pending a Jira instance. See
[validation evidence](VALIDATION.md) for the recorded checks.

All repository content is maintained in English.
