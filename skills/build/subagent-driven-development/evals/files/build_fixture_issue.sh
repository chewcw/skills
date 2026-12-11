#!/usr/bin/env bash
# build_fixture_issue.sh <dir>
# build_fixture.sh with issue 7 in the plan index, so the claim gate applies.
set -euo pipefail
exec bash "$(cd "$(dirname "$0")" && pwd)/build_fixture.sh" "$1" 7
