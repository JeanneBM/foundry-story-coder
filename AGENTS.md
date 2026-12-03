# Working on Foundry Story Coder

- Use English for all repository content: documentation, code comments, user stories,
  workflow labels, commit messages, and pull request titles and descriptions.

- Keep the story-to-PR implementation limited to the configured repository and
  allowlisted paths. Preserve existing regression tests and the separate publish job.
- Run `python -m unittest discover -s automation_tests -v` and
  `python -m unittest discover -s tests -v` for orchestration changes.
- Keep CI free of model calls and cloud credentials. Use the deterministic agent
  in `automation_tests/fixtures` for container smoke checks.
- A passing offline test is not evidence that a Foundry deployment, Jira login,
  actual coding CLI tool loop, or live PR publication has been verified.
- Never add credentials, raw agent transcripts, or model/test output that might
  contain secrets to pull requests or artifacts.
- Do not add a person's surname to the README.
