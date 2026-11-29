# maf-azure-research-loop

The ADK course creator from [multi-agent-loop](https://github.com/xbill9/multi-agent-loop), ported to
Microsoft Agent Framework on Azure, with Microsoft's Phi-4-mini as the model. Sister of
[strands-bedrock-research-loop](https://github.com/xbill9/strands-bedrock-research-loop). A researcher
searches the web, a judge passes or fails the research (up to three rounds), and a content builder
writes the course.

## Use it

```bash
make foundry   # Foundry account, project and the two model deployments (once)
make local     # run it on your machine: http://localhost:8000
make deploy    # put it on Azure Container Apps and print the public URL
make destroy   # delete the resource group and everything in it
```

`make help` lists the rest. Needs a signed-in Azure CLI and `python3` with the packages in the
`Dockerfile`. `make local` runs four processes on the host, no Docker.

## What runs where

- **Model:** Phi-4-mini-instruct on Azure AI Foundry, a pay-per-token (GlobalStandard) deployment,
  for all three agents. Called through its OpenAI-compatible endpoint with an Entra token.
- **Agents:** researcher, judge, content builder, Microsoft Agent Framework 1.26 agents served over
  A2A 1.x with `agent_framework.a2a.A2AExecutor`. On Azure, each is a container app with internal ingress.
- **Web search:** the Foundry `web_search` tool on the Responses API, on `gpt-4.1-mini`. The
  researcher runs it before Phi's turn and Phi writes the research from the results.
- **Workflow:** a MAF `WorkflowBuilder` graph of three executors with typed messages and two
  conditional edges, in the web app process. The web app is the original ADK frontend and the only
  public endpoint.
- **Identity:** one user-assigned managed identity pulls the image and calls both models.
  Locally, your `az login`.

Findings are in [NOTES.md](NOTES.md).
