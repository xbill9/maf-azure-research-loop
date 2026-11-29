# Names and settings shared by every infra script. Source it; override any of these in the environment.
SUB_ID=$(az account show --query id -o tsv)
SUFFIX=${SUFFIX:-$(echo "$SUB_ID" | tr -d - | cut -c1-8)}
LOCATION=${LOCATION:-eastus2}
RG=${RG:-mrl-rg}
FOUNDRY=${FOUNDRY:-mrl-foundry-$SUFFIX}       # AIServices account (custom domain, globally unique)
PROJECT=${PROJECT:-mrl}                       # Foundry project inside it
SEARCH_DEPLOYMENT=${SEARCH_DEPLOYMENT:-gpt-4.1-mini}  # the model behind the web_search tool only
SEARCH_MODEL_VERSION=${SEARCH_MODEL_VERSION:-2025-04-14}
ACR=${ACR:-mrlacr$SUFFIX}                     # container registry (alphanumeric, globally unique)
ENVIRONMENT=${ENVIRONMENT:-mrl-env}           # Container Apps environment
LOGS=${LOGS:-mrl-logs}                        # Log Analytics workspace
IDENTITY=${IDENTITY:-mrl-id}                  # user-assigned managed identity for every app
PHI_MODEL=${PHI_MODEL:-phi-4-mini}            # Foundry Local catalog alias
FOUNDRY_PROJECT_ENDPOINT="https://$FOUNDRY.services.ai.azure.com/api/projects/$PROJECT"
