# LinkedIn demo draft

Draft for review; not published.

A recent interview question became a working demo: can a user story become a tested pull request?

I built Foundry Story Coder, a small Python MVP that reads a story, sends bounded source snapshots to a Codex model deployed in Microsoft Foundry, validates the proposed changes, runs tests, and opens a draft PR for human review.

The first successful live example added percentage discounts to an order-total function:

- One model request, with no repair needed.
- Three existing regression tests preserved and seven new tests added.
- Seven independent acceptance tests passed outside the coding workspace.
- Two changed files published by GitHub Actions as a draft PR.
- 1,981 tokens reported for the successful implementation request.

Getting there exposed practical integration issues, including model tool configuration and GitHub Actions permissions. After the implementation passed, PR creation was still blocked by a repository setting. Retrying just the publishing job reused the verified artifact without another model call.

The model proposes code. The workflow controls where changes may go, protects existing tests, verifies the candidate, and leaves merging to a reviewer.

The demo reads its story from a YAML file. A Jira Cloud adapter is included and tested with mocked responses; connecting a real Jira instance remains a separate integration step.

This proves one bounded story-to-PR path. Broader reliability needs evaluation across more stories.

Repository: https://github.com/JeanneBM/foundry-story-coder
Generated draft PR: https://github.com/JeanneBM/foundry-story-coder/pull/6
Successful workflow: https://github.com/JeanneBM/foundry-story-coder/actions/runs/47181229025

#MicrosoftFoundry #AzureAI #AIEngineering #DevSecOps #GitHubActions

## Suggested demo captures

1. The acceptance criteria in `stories/DEMO-1.yaml`.
2. The successful implementation and publishing jobs in run 47181229025.
3. PR #6 showing the bot author, implementation diff, and generated tests.
4. The sanitized token counts and test results recorded in `VALIDATION.md`.

Avoid displaying secret values or account keys. The separate PR CI status was
`action_required` when inspected; it was not an additional passing CI run.
