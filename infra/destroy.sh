#!/usr/bin/env bash
# Delete everything make deploy created: it all lives in one resource group.
# The Foundry account is soft-deleted on removal; purge it so the name can be reused.
set -euo pipefail
. "$(dirname "$0")/env.sh"
az group delete -n "$RG" --yes
az cognitiveservices account purge -g "$RG" -n "$FOUNDRY" -l "$LOCATION" 2>/dev/null || true
echo "deleted $RG"
