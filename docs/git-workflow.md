# Git workflow

## Local setup

Run `sh scripts/setup-git.sh` after cloning. This installs the repository's
pre-commit hook and configures fast-forward-only pulls, pruning of stale remote
branches on fetch, simple pushes, and reuse of recorded conflict resolutions.
Settings apply only to this checkout. The script does not contact a remote,
change Git author identity, stage files, or commit work.

Configure your own commit author locally if needed. Do not copy another user's
identity from a shared machine. Check `git remote -v` before any fetch or push.
Remote changes do not transfer code or establish authenticated account ownership.
Existing remote-tracking refs can describe the previous remote until the next
authorized fetch; do not use them as evidence of the new remote's state.

## Branches and commits

- Keep `main` releasable. Use `codex/short-description` for new work; existing
  feature branches can retain their names.
- Make one logical change per commit with `type(scope): concise summary` subjects.
- Review `git diff`, stage specific paths or hunks with `git add -p`, then review
  `git diff --cached` before committing. Avoid staging unrelated work.
- The local hook rejects commits on `main` and `master` and checks the staged
  patch for whitespace errors and newly introduced conflict markers.
- Pull with fast-forward only. If branches diverge, choose a merge or rebase
  deliberately; do not rewrite shared history or force-push the default branch.
- Keep environment examples and dependency lockfiles tracked. Ignore rules do
  not remove files already tracked, and are not a substitute for a privacy review.

## Pull requests and checks

Follow [CONTRIBUTING.md](../CONTRIBUTING.md) and the PR template. Run `make check`
and the tests appropriate to the change. CI exercises backend, frontend, MCP,
serving rollout, browser smoke tests, and final container image security.
Workflows use read-only repository permissions and do not deploy releases.

Review code, commit messages, PR text, fixtures, and media for secrets or private
data before publishing. Use synthetic demo data. User-visible changes require a
changelog entry and visual evidence; internal Git and CI changes do not.

## Hosted repository rules

These are the intended settings for the default branch. This document and local
hooks do **not** enable GitHub branch protection. Apply the settings only through
an explicitly authorized repository account after CI has run on that repository:

- Require a pull request and resolution of review conversations before merging.
- Require the checks from Tests (`serving-rollout`, `backend`, `frontend`, `mcp`,
  `e2e`) and every Image security matrix job. Select the exact check names shown
  by GitHub after the first run, and require the branch to be up to date.
- Block branch deletion and force pushes. Require linear history and use squash
  merges for pull requests.
- Delete feature branches after merge. Require an approving review when a second
  maintainer is available; avoid making a sole maintainer's PRs impossible to merge.

Authenticated remote operations must follow the account authorization rules in
the workspace instructions. Local setup alone grants no permission to publish.
