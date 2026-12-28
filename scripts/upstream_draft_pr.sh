#!/usr/bin/env bash
# Open or refresh the draft pull request that goes with the upstream maintenance issue.
#
#   scripts/upstream_draft_pr.sh ISSUE REPORT_JSON
#
# Run by .github/workflows/upstream-check.yml from a full checkout of main, with GH_TOKEN and
# GH_REPO set. The pull request only records the reported upstream state in docs/: it never edits
# skills, and it stays a draft until a person has reviewed the changes. Once somebody else has
# committed to the branch, this script leaves it alone.
set -euo pipefail

issue=$1
report=$2
branch="upstream-review"
bot="41898282+github-actions[bot]@users.noreply.github.com"

old=""
if git fetch --quiet origin "+refs/heads/$branch:refs/remotes/origin/$branch" 2>/dev/null; then
  old=$(git rev-parse "origin/$branch")
  emails=$(git log --format='%ae%n%ce' "origin/main..origin/$branch")
  if [ -n "$(grep -vxF "$bot" <<<"$emails" || true)" ]; then
    echo "$branch has commits by somebody else: leaving it alone."
    exit 0
  fi
fi

git switch --quiet --force-create "$branch"
python3 scripts/upstream_check.py mark-reviewed --report "$report"
python3 scripts/upstream_check.py render
if git diff --quiet; then
  echo "No upstream state to record."
  exit 0
fi

# The review date changes on every run, so it does not count as a new state.
state() { grep -v '"date":'; }
pushed=""
if [ -z "$old" ] || [ "$(git show "$old:docs/sources.json" | state)" != "$(state <docs/sources.json)" ]; then
  git -c user.name="github-actions[bot]" -c user.email="$bot" commit --quiet \
    -m "Record the upstream state to review" -m "Refs #$issue" docs/sources.json docs/sources.md
  # The lease makes the push fail if the branch appeared or moved since the fetch above.
  git push --quiet --force-with-lease="refs/heads/$branch:$old" origin "$branch"
  pushed=1
fi

body="Closes #$issue

**Nobody has reviewed these changes yet.** This draft only records the upstream state listed in #$issue. Merging it as it is would hide those changes.

- [ ] Read the diffs linked in #$issue.
- [ ] Update the affected skills and \`CHANGELOG.md\` in this branch (\`$branch\`), or say here why no change is needed.
- [ ] Run \`make check\`.
- [ ] Mark this pull request as ready for review.

The workflow stops updating this branch once somebody else commits to it. Until then, CI waits for \"Approve and run\", because a workflow opened the pull request."

pr=$(gh pr list --head "$branch" --state open --json number --jq '.[0].number // empty')
if [ -z "$pr" ]; then
  gh pr create --draft --base main --head "$branch" --title "Review upstream changes" --body-file - <<<"$body"
elif [ -n "$pushed" ]; then
  gh pr ready "$pr" --undo
  gh pr edit "$pr" --body-file - <<<"$body"
else
  echo "Pull request #$pr already records this state."
fi
