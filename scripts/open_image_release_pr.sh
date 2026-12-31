#!/usr/bin/env bash
set -euo pipefail

# Opens the pull request that plan_image_release.py asked for: one changelog
# fragment on a new branch, cut from the commit of main that was scanned.
#
# The branch is created, never updated: GitHub refuses to create a ref that
# exists, so a second run stops there and leaves what was pushed to it alone.
#
# GH_TOKEN must be the release app's token. A pull request opened with
# GITHUB_TOKEN does not get its required checks started.

: "${GH_TOKEN:?}" "${PLAN:?}" "${BRANCH:?}" "${BASE_SHA:?}" "${GITHUB_REPOSITORY:?}" "${GITHUB_RUN_ID:?}"

repo="repos/${GITHUB_REPOSITORY}"
summary="${GITHUB_STEP_SUMMARY:-/dev/stdout}"

# Unique, so it cannot replace a fragment still waiting for its release. The run
# id does not lead: build_changelog.py would read it as the PR number.
path="changelog.d/image-security-fixes-${GITHUB_RUN_ID}.security.md"

base_tree=$(gh api "${repo}/git/commits/${BASE_SHA}" --jq .tree.sha)
tree=$(jq -n --argjson plan "$PLAN" --arg base "$base_tree" --arg path "$path" \
  '{base_tree: $base, tree: [{path: $path, mode: "100644", type: "blob", content: $plan.fragment}]}' |
  gh api --method POST "${repo}/git/trees" --input - --jq .sha)

# No author: GitHub then records the app and signs the commit. The subject is
# the PR title, because a one-commit PR squashes with the commit's subject.
commit=$(jq -n --argjson plan "$PLAN" --arg tree "$tree" --arg parent "$BASE_SHA" \
  '{message: $plan.title, tree: $tree, parents: [$parent]}' |
  gh api --method POST "${repo}/git/commits" --input - --jq .sha)

if ! jq -n --arg ref "refs/heads/${BRANCH}" --arg sha "$commit" '{ref: $ref, sha: $sha}' |
  gh api --method POST "${repo}/git/refs" --input - >/dev/null; then
  echo "::error::Could not create ${BRANCH}. If it exists now, another run or a person made it; it was not touched."
  exit 1
fi

if ! url=$(jq -n --argjson plan "$PLAN" --arg head "$BRANCH" \
  '{title: $plan.title, body: $plan.body, head: $head, base: "main"}' |
  gh api --method POST "${repo}/pulls" --input - --jq .html_url); then
  echo "::error::${BRANCH} was pushed, but its pull request could not be opened. Open it by hand, or delete the branch and run the workflow again."
  exit 1
fi

echo "Opened ${url}. Merge it, then the release PR, to publish the fixes." | tee -a "$summary"
