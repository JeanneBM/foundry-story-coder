# Validation — 2026-12-03

- 32 orchestration tests passed with `python -m unittest discover -s automation_tests -v`.
- 3 baseline application tests passed with `python -m unittest discover -s tests -v`.
- The example user story passed local schema/repository validation.
- Both workflow YAML files parsed and their basic structure was checked.
- Python sources compiled successfully.

Coverage includes the Jira Cloud adapter with a mocked HTTP response; both CLI
configurations; repository/path restrictions; immutable baseline tests;
publication conflict checks; the repair limit; and rejecting a new test file
that does not add discovered tests.

Docker is unavailable in the local execution environment. The GitHub CI workflow
includes a separate container smoke job: it builds both real coding CLIs and
checks their versions, then exercises the complete candidate/test/apply flow
with deterministic CLI stand-ins. See the [CI runs](https://github.com/JeanneBM/foundry-story-coder/actions/workflows/ci.yml)
for the observed result of that job.

The MVP also maintains seven story-specific acceptance checks outside the coding
workspace. The container job rejects the unchanged application before verifying
the implementation produced by each deterministic CLI stand-in. Execution results
are recorded in `run.json`; failed runs cannot produce a publishable bundle, and
the production publisher rejects offline bundles.

Live Jira authentication, model inference against the selected Foundry deployments,
the Codex sandbox with real tool calls, and automated PR publication still need
an integration run after configuration. Offline checks do not establish those
capabilities. No Azure resources were created or model calls made by validation.
