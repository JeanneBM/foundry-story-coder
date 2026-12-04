# Validation — updated 2026-12-04

## Current live evidence

The file-based MVP completed successfully on **2026-12-03**.
[Workflow run 47181229025](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47181229025)
has conclusion `success`; its publisher created
[PR #6](https://github.com/JeanneBM/foundry-story-coder/pull/6) as a draft authored by
`github-actions[bot]`. It was merged into main on 2026-12-03 at 23:34:18 UTC
(commit `6a29d6198a41aabb378112b9e50438c5c02cc54f`).

| Observation | Result |
| --- | --- |
| Source | `stories/DEMO-1.yaml`; no live Jira instance used |
| Engine | `codex-api`, direct Responses adapter; no Codex CLI execution |
| Deployment | `story-coder-codex`, configured as GPT-5.1 Codex Mini in Microsoft Foundry |
| Base commit | `5bd8ede2a8f1ad4b6a3e75faaf741fb107e5d144` |
| Baseline | 3 application tests passed before inference |
| Coding | 1 request; candidate passed on attempt 1 of at most 3 |
| Candidate verification | 10 tests: 3 preserved original tests plus 7 generated tests |
| Independent verification | 7 trusted acceptance tests outside the coding workspace |
| Changes | `src/shop.py` and new `tests/test_shop_discount.py` |
| Input tokens reported | 977; cached input 0 |
| Output tokens reported | 1004, including 576 reasoning tokens |
| Total tokens reported | 1981; reasoning is already included in output |
| Generated commit | `cb41b2af2bc69d4c32789795bdb938fabb941660` |
| Publication | Draft PR #6 created automatically, then merged by the repository owner; no automatic merge or deployment |
| Final PR CI | [Run 47223621716](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47223621716): unit and container-smoke jobs passed; a separate intermittent marker issue was later identified (see below) |

The independent suite checks discount arithmetic, compatibility with existing
callers, empty orders, zero/full discounts, out-of-range discounts, and rejection
of negative prices even with a full discount. Passing it supports these criteria
for the tested inputs; it is not evidence of general autonomous programming ability.

### Run attempts and recovery

1. Attempt 1 stopped at baseline tests, before a model request. The captured
   status does not establish the underlying runner failure. CI on the same base
   commit passed, and the next attempt passed baseline verification.
2. Attempt 2 generated and verified the implementation. Publication then failed:
   `GitHub Actions is not permitted to create or approve pull requests`.
   The verified changes had already been pushed to a separate branch.
3. After the repository Actions setting was enabled, attempt 3 reran the publisher.
   It downloaded the original verified artifact, revalidated it, and created
   PR #6. It did not invoke the model again.

The coding/verification step ran from 20:23:34 to 20:23:49 UTC; PR publication
completed at 22:35:08 UTC after the permission-setting intervention. The short
implementation-step duration excludes runner setup and the publication delay.

### Evidence references

- [Verified bundle, artifact 15770096472](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47181229025/artifacts/15770096472):
  `changes.json`, `report.md`, and sanitized `run.json`.
- Verified artifact ZIP SHA-256:
  `0b0519426f28ee082bf210b6634a38d54f34afb7be157983db1968485f80f8e4`.
- [Execution status, artifact 15770276396](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47181229025/artifacts/15770276396).
- Successful publication job: `144655472865`.
- [Main CI 47181229331](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47181229331):
  offline validation on the same base commit passed.

Artifacts have seven-day retention. The verified bundle was downloaded on
2026-12-04 and checked against its original ZIP SHA-256. Its three original files
are preserved under [evidence/2026-12-03-live-demo/](evidence/2026-12-03-live-demo/),
with [provenance](evidence/2026-12-03-live-demo/provenance.json). Generated file
contents were also compared with the merged implementation before preservation.
This preserves the observed result after Actions artifact expiry. Raw provider responses, reasoning text, credentials,
and raw candidate test logs are not copied into this record. Token counts are
provider-reported usage, not an invoice or a hard currency spending cap.

### What remains unverified

- Jira authentication, fetching a real issue, and a live Jira Automation trigger.
- Successful live implementation using the optional Codex CLI or Claude Code.
- Reliable performance across multiple stories, other repositories, or other stacks.

## Post-publication CI fixture correction

After approval, the separate PR CI ran its jobs. Unit/application tests passed,
but container smoke failed with:
`The unchanged application must fail the story acceptance suite`.
It was checking the actual PR application, which now correctly implemented
the discount story. This was an invalid negative-control assumption in the
smoke test, rather than a failure of the generated discount implementation.

A separately prepared follow-up commit in PR #6 builds a disposable smoke-test project
from `automation_tests/fixtures/baseline/`. It copies the trusted test harness,
story and acceptance suite, and preserves both the negative acceptance control and
the full deterministic coding/test/apply flow. It never resets the real
application or copies its new tests into the pre-story fixture.

Local verification passed 69 orchestration tests, 10 application tests and the
7 trusted acceptance tests. The new regression simulates an already-implemented
application and confirms the frozen fixture still passes its 3 baseline tests
while failing the story acceptance suite (7 checks). Container verification passed
in [PR CI run 47223621716](https://github.com/JeanneBM/foundry-story-coder/actions/runs/47223621716)
before PR #6 was merged. This correction made zero model requests and
does not change the original model-generated implementation or regression tests.

## Test-marker stream correction — 2026-12-04

The original runner wrote unittest progress/results to stderr and its success
marker to stdout. Docker transports these streams separately; merging them could
place `STORY_TESTS_PASSED` within an unfinished verbose progress line. The
orchestrator deliberately accepts a marker only as a complete line, so a passing
suite could be classified as failed. This affects baseline and candidate checks:
a false candidate failure could trigger an unnecessary bounded repair request.

The runner now writes unittest output to stdout and prefixes each success marker
with a newline. Empty, failing, skipped and expected-failure suites remain blocked;
the orchestrator's strict marker parser is unchanged.

Two deterministic regression tests cover stderr separation and a marker following
unterminated output. Both tests fail against the previous runner and pass with
the correction. Locally, 71 orchestration tests, 10 application tests and the
7 trusted acceptance checks pass. Docker is unavailable in this execution
environment; the PR container job validates the real `python:3.12-slim` path.
No additional Foundry requests were made.

The first live attempt's baseline failure could have this cause, but its raw test
logs were not retained, so that retrospective attribution remains unproven.

## Historical checks and troubleshooting

The sections below describe the state **at each earlier stage**. Statements that
live implementation was unverified refer to those stages; the current evidence
above supersedes that status.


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

At that stage, successful live model implementation, automated PR publication,
and live Jira authentication were unverified. Model-free CI checks did not establish them.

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
preparing this change. At that stage, a successful live implementation and PR publication remained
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
model request was made while preparing this fix. At that stage, successful live story
implementation and PR publication remained unverified.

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
fixture and mocked API transport. At that stage, a successful live API implementation and automatic
PR publication required a new `codex-api` run after merging the adapter. The
current live evidence above records that subsequent run.
