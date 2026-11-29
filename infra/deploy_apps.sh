#!/usr/bin/env bash
# Images built in Azure Container Registry; five Container Apps in one environment:
#   mrl-model            Foundry Local + Phi-4-mini, internal ingress only
#   mrl-researcher/judge/content-builder   MAF agents over A2A, internal ingress only
#   mrl-web              the frontend and the workflow, the only public endpoint
# One user-assigned identity pulls the images and calls the Foundry web_search tool.
set -euo pipefail
. "$(dirname "$0")/env.sh"
cd "$(dirname "$0")/.."
TAG=${TAG:-$(git rev-parse --short HEAD 2>/dev/null || date +%s)}

az group create -n "$RG" -l "$LOCATION" -o none
az acr show -n "$ACR" -o none 2>/dev/null || az acr create -g "$RG" -n "$ACR" --sku Basic -o none
az acr build -r "$ACR" -t "mrl-agents:$TAG" . --no-logs -o none
# The model image carries the 4.9 GB of weights; rebuilt only when model/ changes.
MODEL_TAG=$(git log -1 --format=%h -- model 2>/dev/null || echo "$TAG")
az acr repository show -n "$ACR" --image "mrl-model:$MODEL_TAG" -o none 2>/dev/null ||
  az acr build -r "$ACR" -t "mrl-model:$MODEL_TAG" --build-arg PHI_MODEL="$PHI_MODEL" model --no-logs -o none --timeout 7200

az identity show -g "$RG" -n "$IDENTITY" -o none 2>/dev/null || az identity create -g "$RG" -n "$IDENTITY" -o none
ID_RES=$(az identity show -g "$RG" -n "$IDENTITY" --query id -o tsv)
ID_PRINCIPAL=$(az identity show -g "$RG" -n "$IDENTITY" --query principalId -o tsv)
ID_CLIENT=$(az identity show -g "$RG" -n "$IDENTITY" --query clientId -o tsv)
for pair in "AcrPull:$(az acr show -n "$ACR" --query id -o tsv)" \
            "Foundry User:$(az cognitiveservices account show -g "$RG" -n "$FOUNDRY" --query id -o tsv)"; do
  role=${pair%%:*}; scope=${pair#*:}
  [ -n "$(az role assignment list --assignee "$ID_PRINCIPAL" --role "$role" --scope "$scope" --query [0].id -o tsv)" ] ||
    az role assignment create --assignee-object-id "$ID_PRINCIPAL" --assignee-principal-type ServicePrincipal \
      --role "$role" --scope "$scope" -o none
done

if ! az monitor log-analytics workspace show -g "$RG" -n "$LOGS" -o none 2>/dev/null; then
  az monitor log-analytics workspace create -g "$RG" -n "$LOGS" -l "$LOCATION" -o none
fi
if ! az containerapp env show -g "$RG" -n "$ENVIRONMENT" -o none 2>/dev/null; then
  az containerapp env create -g "$RG" -n "$ENVIRONMENT" -l "$LOCATION" \
    --logs-workspace-id "$(az monitor log-analytics workspace show -g "$RG" -n "$LOGS" --query customerId -o tsv)" \
    --logs-workspace-key "$(az monitor log-analytics workspace get-shared-keys -g "$RG" -n "$LOGS" --query primarySharedKey -o tsv)" -o none
fi
DOMAIN=$(az containerapp env show -g "$RG" -n "$ENVIRONMENT" --query properties.defaultDomain -o tsv)
internal() { echo "https://$1.internal.$DOMAIN/"; }

app() {  # name, image, port, ingress, cpu, memory, command, env...
  local name=$1 image=$2 port=$3 ingress=$4 cpu=$5 mem=$6 cmd=$7; shift 7
  local args=(-g "$RG" -n "$name" --image "$ACR.azurecr.io/$image" --cpu "$cpu" --memory "$mem"
              --min-replicas 1 --max-replicas 1 -o none)
  # --command takes the executable alone; its arguments go in --args.
  [ -n "$cmd" ] && args+=(--command "${cmd%% *}" --args "${cmd#* }")
  if az containerapp show -g "$RG" -n "$name" -o none 2>/dev/null; then
    az containerapp update "${args[@]}" --set-env-vars "PORT=$port" "$@"
  else
    az containerapp create "${args[@]}" --env-vars "PORT=$port" "$@" --environment "$ENVIRONMENT" \
      --ingress "$ingress" --target-port "$port" \
      --user-assigned "$ID_RES" --registry-server "$ACR.azurecr.io" --registry-identity "$ID_RES"
  fi
  echo "$name ready"
}

AGENT_ENV=("MODEL_URL=$(internal mrl-model)v1" "AZURE_CLIENT_ID=$ID_CLIENT"
           "FOUNDRY_PROJECT_ENDPOINT=$FOUNDRY_PROJECT_ENDPOINT" "SEARCH_DEPLOYMENT=$SEARCH_DEPLOYMENT")
app mrl-model "mrl-model:$MODEL_TAG" 5273 internal 4 8Gi ""
app mrl-researcher "mrl-agents:$TAG" 8001 internal 0.5 1Gi "python researcher.py" "${AGENT_ENV[@]}" "PUBLIC_URL=$(internal mrl-researcher)"
app mrl-judge "mrl-agents:$TAG" 8002 internal 0.5 1Gi "python judge.py" "${AGENT_ENV[@]}" "PUBLIC_URL=$(internal mrl-judge)"
app mrl-content-builder "mrl-agents:$TAG" 8003 internal 0.5 1Gi "python content_builder.py" "${AGENT_ENV[@]}" "PUBLIC_URL=$(internal mrl-content-builder)"
app mrl-web "mrl-agents:$TAG" 8000 external 0.5 1Gi "python /app/app/main.py" \
  "RESEARCHER_URL=$(internal mrl-researcher)" "JUDGE_URL=$(internal mrl-judge)" "CONTENT_BUILDER_URL=$(internal mrl-content-builder)"
echo "UI: https://$(az containerapp show -g "$RG" -n mrl-web --query properties.configuration.ingress.fqdn -o tsv)"
