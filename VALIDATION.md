# Validation — 2026-12-03

- 40 orchestration tests passed with `python -m unittest discover -s automation_tests -v`.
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

The [first live run](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47107563559)
stopped at the coding stage with the original generic clarification error. It
did not create a PR. That error did not distinguish an absent final result,
workspace access problems, and genuinely unclear requirements.

The adapter now allows Codex to inspect files through its sandboxed shell,
requires a structured terminal result, and records fixed diagnostic categories
without publishing transcripts or credentials. CI includes a model-free read/write
probe of the real Codex workspace sandbox before the deterministic end-to-end test.
The probe also requires an attempted write outside the workspace to be denied.
Codex now runs natively on the GitHub runner under a separate unprivileged
account, without sudo or Docker group membership. The runner grants that account
access to the temporary candidate tree only. This avoids nesting Bubblewrap inside
Docker. Claude and candidate tests retain their existing container restrictions.
The updated native probe must pass on GitHub Actions before another paid demo run.

Successful live model implementation, automated PR publication, and live Jira
authentication remain unverified. Model-free CI checks do not establish them.
