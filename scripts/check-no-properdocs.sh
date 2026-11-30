#!/usr/bin/env bash
#
# Fail if the unverified "properdocs" package, or anything named after it, is
# installed in the active Python environment. requirements.txt explains why.

set -euo pipefail

installed="$(python -m pip list --format=freeze)"

if grep -i '^properdocs' <<<"$installed"; then
  echo "properdocs is installed. Check the bounds in requirements.txt." >&2
  exit 1
fi

echo "properdocs is not installed."
