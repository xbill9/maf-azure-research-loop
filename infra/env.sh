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
MODEL_ID=${MODEL_ID:-Phi-4-mini-instruct}     # hosted Phi deployment that runs the three agents
MODEL_VERSION=${MODEL_VERSION:-1}
MODEL_CAPACITY=${MODEL_CAPACITY:-20}          # GlobalStandard: 20 = 20 requests, 20,000 tokens per minute
FOUNDRY_PROJECT_ENDPOINT="https://$FOUNDRY.services.ai.azure.com/api/projects/$PROJECT"
MODEL_ENDPOINT="https://$FOUNDRY.services.ai.azure.com/openai/v1"
