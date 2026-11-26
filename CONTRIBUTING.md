# Contributing to ContentSuite

ContentSuite is developed as a commercial creator workspace. Discuss proposed contributions with the maintainers before submitting code. Any contribution license or rights grant must be agreed explicitly; this document does not establish a contributor license agreement or transfer ownership.

Only submit work you have the right to contribute. Preserve third-party copyright and license notices. The repository README records the project's source attribution.

## Development

Run `sh scripts/setup-git.sh` once per clone and follow the
[Git workflow and repository rules](docs/git-workflow.md).

Follow [the development guide](docs/development.md). Use synthetic data in tests and screenshots. Never commit credentials, private recordings, customer information, or internal service details.

Run `make check` and the tests appropriate to your change. User-visible changes need a plain-language entry in [CHANGELOG.md](CHANGELOG.md) and visual verification. Use a real pull-request link once one exists; local release notes can link to the relevant product page while work remains unpublished.
