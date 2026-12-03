# Validation — 2026-12-03

- 68 orchestration tests passed with `python -m unittest discover -s automation_tests -v`.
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

## Provider diagnosis after the second live run

[Run 47117232486](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47117232486)
passed baseline tests and the native sandbox probe, then failed at coding with
`rate_limited`. Its second attempt failed with the same classification after the
deployment capacity was increased from 25 to 100. Publication was skipped. The
old artifacts do not contain the underlying provider response; TPM, RPM, billing,
and shared-capacity causes cannot be distinguished from these records alone.

The diagnostic addition is tested offline with mocked HTTP responses, including
TPM/RPM throttling, shared capacity, billing quota, failed responses, redirects,
connection failures, secret exclusion, a fixed 32-token output budget, and no retry.
Preview mode makes zero network requests. No live diagnostic request was made while
preparing this change. A successful live implementation and PR publication remain
unverified.

## Live access and edit-tool configuration

[Diagnostic run 47152170788](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47152170788)
returned HTTP 200 with a completed response. Reported usage was 10 input and 14
output tokens. Effective limits were 100 RPM and 100,000 TPM.

[Coding run 47154925563](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47154925563)
completed one model turn, then stopped with `requirements` (`needs_clarification`).
It reported 23,911 input tokens, including 15,872 cached input tokens, and 524
output tokens. Baseline tests and the sandbox probe passed; publication was skipped.
The structured final result did not contain a clarification question, so the exact
model rationale cannot be recovered from this artifact.

Inspection of the pinned CLI identified a configuration blocker: an unrecognized
deployment alias gets fallback metadata with no `apply_patch` tool, while our task
requires edits through that tool. An explicit deployment catalog now enables it.
The actual pinned CLI parsed this catalog locally without a model request. The
new CI protocol regression uses a local API stand-in to compare fallback versus
explicit tool availability and verify a fixed native patch. No additional live
model request was made while preparing this fix. Successful live story
implementation and PR publication remain unverified.

The real-CLI protocol check also exposed process cleanup across the sudo UID
boundary. Cleanup now signals only the invocation's own process group using the
native launch authority when a direct signal is denied. Other subprocess cleanup
does not elevate. Unit coverage includes the UID boundary and an already-exited
group race; native behavior is checked by the same model-free CI protocol test.

## Bounded direct Codex API adapter

[Run 47160122224](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47160122224)
used the merged edit-tool profile but still returned `requirements`. The profile
fix addresses a verified CLI configuration defect; it did not establish the model's
exact reason for requesting clarification or produce a successful implementation.

The new default `codex-api` mode uses the same Foundry deployment with explicit
source snapshots and structured file output. It skips CLI installation and tool
execution, caps full request JSON at 32 KB and output at 4096 tokens, and makes no
HTTP retries. At most three requests are possible through the existing repair loop.
No live model request was made while preparing this adapter.

Offline tests cover request construction, source inclusion, token/size bounds,
throttling without retry, output limits, refusal handling, omission of reasoning
from results, immutable baseline tests, file/path conflicts, and validation before
writes. Container CI also exercises the adapter with the fixed implementation
fixture and mocked API transport. A successful live API implementation and automatic
PR publication still require a new `codex-api` run after merging this change.
