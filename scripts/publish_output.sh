#!/usr/bin/env bash
# Publish a folder as the single commit of the 'output' branch - carefully.
#
#   scripts/publish_output.sh <folder> [branch] [remote]
#
# The README shows these files straight from the branch, so the rules are:
#   * a file that is published and was NOT rebuilt in this run is kept exactly as it is
#   * an empty or malformed file never replaces a good one
#   * if the branch cannot be read, nothing is pushed (better stale than gone)
#   * nothing changed -> no commit
set -euo pipefail

dir=${1:?usage: publish_output.sh <folder> [branch] [remote]}
branch=${2:-output}
remote=${3:-origin}
[ -d "$dir" ] || { echo "::error::$dir does not exist"; exit 1; }

retry() {            # retry <attempts> <command...>  (waits 5s, 10s, 15s ... in between)
  local attempts=$1 i; shift
  for ((i = 1; i <= attempts; i++)); do
    "$@" && return 0
    [ "$i" -lt "$attempts" ] && sleep $((i * ${RETRY_PAUSE:-5}))
  done
  return 1
}

valid() {            # valid <file>: non-empty, and well-formed if it is SVG or JSON
  [ -s "$1" ] || return 1
  case "$1" in
    *.svg) python3 -c 'import sys, xml.dom.minidom as m; sys.exit(0 if m.parse(sys.argv[1]).documentElement.tagName == "svg" else 1)' "$1" 2>/dev/null ;;
    *.json) python3 -c 'import json, sys; json.load(open(sys.argv[1], encoding="utf-8"))' "$1" 2>/dev/null ;;
    *) return 0 ;;
  esac
}

list_remote() { heads=$(git ls-remote --heads "$remote" "$branch"); }

# 1. What is published now?
heads=""
if ! retry 4 list_remote; then
  echo "::error::could not reach '$remote' - nothing was published, the old files stay"
  exit 1
fi
old=""
if [ -n "$heads" ]; then
  if ! retry 4 git fetch --quiet --no-tags --depth=1 "$remote" "+refs/heads/$branch:refs/remotes/$remote/$branch"; then
    echo "::error::could not read the '$branch' branch - nothing was published, the old files stay"
    exit 1
  fi
  old="refs/remotes/$remote/$branch"
fi

# 2. The new snapshot starts as a copy of the published one (a private index, so neither
#    the checkout nor its index is touched) ...
git_dir=$(git rev-parse --absolute-git-dir)
index=$(mktemp -u)
trap 'rm -f "$index"' EXIT
if [ -n "$old" ]; then
  GIT_INDEX_FILE="$index" git read-tree "$old"
fi

#    ... broken files are thrown out before they can replace anything ...
rejected=0
while IFS= read -r -d '' file; do
  if ! valid "$file"; then
    rejected=$((rejected + 1))
    rm -f "$file"
    echo "::warning::${file#"$dir"/} was empty or malformed and is not published"
  fi
done < <(find "$dir" -type f -print0)

#    ... and this run's files are laid over it. Whatever the folder does not have keeps
#    its published entry as it is - content, mode, symlink, any file name.
kept=0
if [ -n "$old" ]; then
  while IFS= read -r -d '' name; do
    if [ ! -e "$dir/$name" ] && [ ! -L "$dir/$name" ]; then
      kept=$((kept + 1))
      echo "kept   $name (not rebuilt in this run)"
    fi
  done < <(git -c core.quotePath=false ls-tree -r -z --name-only "$old")
fi
(cd "$dir" && GIT_INDEX_FILE="$index" git --git-dir="$git_dir" --work-tree=. add --ignore-removal -- .)
count=$(GIT_INDEX_FILE="$index" git ls-files -z | tr -cd '\0' | wc -c | tr -d ' ')
if [ "$count" -eq 0 ]; then
  echo "::error::nothing to publish"
  exit 1
fi

# 3. One snapshot commit.
tree=$(GIT_INDEX_FILE="$index" git write-tree)
if [ -n "$old" ] && [ "$tree" = "$(git rev-parse "$old^{tree}")" ]; then
  echo "nothing changed - '$branch' is already up to date ($kept kept, $rejected rejected)"
  exit 0
fi
commit=$(git -c user.name="github-actions[bot]" \
             -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
             commit-tree "$tree" -m "Profile assets ($(date -u +%Y-%m-%dT%H:%MZ))")

# 4. Push. The branch is a single snapshot, so this replaces it (like the Pages action did).
if ! retry 4 git push --quiet --force "$remote" "$commit:refs/heads/$branch"; then
  echo "::error::push to '$branch' failed - the old files stay"
  exit 1
fi
echo "published $count files to '$branch' ($kept kept from before, $rejected rejected)"
