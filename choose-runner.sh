#!/usr/bin/env bash
# Writes runner=<label> to $GITHUB_OUTPUT: $FLEET if $SWITCH is `auto` and the
# badge at $BADGE says `up`, and $HOSTED in every other case. It never fails.
#
# A badge without any check behind it, because the check was deleted, says `up`
# with a total of 0. Only a .json3 badge tells a late check from one that is up.

set -o pipefail
runner=$HOSTED
if [ "$SWITCH" != auto ]; then
  reason="the switch isn't auto"
elif [ -z "$FLEET" ]; then
  reason="no fleet label was given"
elif [[ $BADGE != *.json3 ]]; then
  reason="no .json3 badge was given"
else
  # --slurp, so that anything after the first object counts too.
  if curl --silent --fail --max-time 5 "$BADGE" 2>/dev/null |
    jq --slurp --exit-status 'length == 1 and (.[0] | .status == "up" and (.total | type == "number" and . > 0))' >/dev/null 2>&1; then
    runner=$FLEET
    reason="the switch is auto and the badge says up"
  else
    reason="the badge doesn't say up"
  fi
fi

echo "Jobs go to $runner: $reason."
echo "runner=$runner" >> "$GITHUB_OUTPUT"
