#!/bin/sh
# Apply repository-local settings. Does not contact any remote or set identity.
set -eu

root=$(git rev-parse --show-toplevel)
cd "$root"

existing_hooks=$(git config --local --get core.hooksPath || true)
if [ -n "$existing_hooks" ] && [ "$existing_hooks" != ".githooks" ]; then
  echo "An existing local hooks path is configured; review it before installing .githooks." >&2
  exit 1
fi

git config --local core.hooksPath .githooks
git config --local core.autocrlf input
git config --local pull.ff only
git config --local fetch.prune true
git config --local push.default simple
git config --local push.followTags false
git config --local rerere.enabled true
echo "Repository-local Git settings and pre-commit hook installed."
