#!/usr/bin/env bash
# Foundry account and project, and the two hosted models: Phi-4-mini-instruct for the three
# agents, gpt-4.1-mini behind the web_search tool. Both are pay-per-token (GlobalStandard).
set -euo pipefail
. "$(dirname "$0")/env.sh"

az group create -n "$RG" -l "$LOCATION" -o none
if ! az cognitiveservices account show -g "$RG" -n "$FOUNDRY" -o none 2>/dev/null; then
  az cognitiveservices account create -g "$RG" -n "$FOUNDRY" -l "$LOCATION" \
    --kind AIServices --sku S0 --custom-domain "$FOUNDRY" --allow-project-management --yes -o none
fi
if ! az cognitiveservices account project show -g "$RG" -n "$FOUNDRY" --project-name "$PROJECT" -o none 2>/dev/null; then
  az cognitiveservices account project create -g "$RG" -n "$FOUNDRY" --project-name "$PROJECT" -l "$LOCATION" -o none
fi
if ! az cognitiveservices account deployment show -g "$RG" -n "$FOUNDRY" --deployment-name "$SEARCH_DEPLOYMENT" -o none 2>/dev/null; then
  az cognitiveservices account deployment create -g "$RG" -n "$FOUNDRY" --deployment-name "$SEARCH_DEPLOYMENT" \
    --model-name "$SEARCH_DEPLOYMENT" --model-version "$SEARCH_MODEL_VERSION" --model-format OpenAI \
    --sku-name GlobalStandard --sku-capacity 50 -o none
fi
if ! az cognitiveservices account deployment show -g "$RG" -n "$FOUNDRY" --deployment-name "$MODEL_ID" -o none 2>/dev/null; then
  az cognitiveservices account deployment create -g "$RG" -n "$FOUNDRY" --deployment-name "$MODEL_ID" \
    --model-name "$MODEL_ID" --model-version "$MODEL_VERSION" --model-format Microsoft \
    --sku-name GlobalStandard --sku-capacity "$MODEL_CAPACITY" -o none
fi

# The signed-in user calls both models from `make local`.
ME=$(az ad signed-in-user show --query id -o tsv)
SCOPE=$(az cognitiveservices account show -g "$RG" -n "$FOUNDRY" --query id -o tsv)
az role assignment create --assignee-object-id "$ME" --assignee-principal-type User \
  --role "Foundry User" --scope "$SCOPE" -o none
echo "FOUNDRY_PROJECT_ENDPOINT=$FOUNDRY_PROJECT_ENDPOINT"
echo "MODEL_ENDPOINT=$MODEL_ENDPOINT ($MODEL_ID)"
