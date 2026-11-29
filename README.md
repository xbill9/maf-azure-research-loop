# maf-azure-research-loop

The ADK course creator from [multi-agent-loop](https://github.com/xbill9/multi-agent-loop), ported to
Microsoft Agent Framework on Azure, with a Microsoft model running locally. Sister of
[strands-bedrock-research-loop](https://github.com/xbill9/strands-bedrock-research-loop). A researcher
searches the web, a judge passes or fails the research (up to three rounds), and a content builder
writes the course.

## Use it

```bash
make foundry   # Foundry account, project and the web_search model (once; local and deploy both need it)
make local     # run it on your machine: http://localhost:8000
make deploy    # put it on Azure Container Apps and print the public URL
make destroy   # delete the resource group and everything in it
```

`make help` lists the rest. Needs a signed-in Azure CLI and `python3` with the packages in the
`Dockerfile` and `model/Dockerfile`. `make local` runs five processes on the host, no Docker.

## What runs where

- **Model:** Phi-4-mini (`Phi-4-mini-instruct-generic-cpu:5`, 4.9 GB, int4 for CPU) on
  [Foundry Local](https://learn.microsoft.com/azure/foundry-local/), behind its OpenAI-compatible API.
  One server for all three agents. Locally it uses the host's model cache; on Azure it is its own
  container app (4 vCPU, 8 GiB) with the weights baked into the image.
- **Agents:** researcher, judge, content builder, Microsoft Agent Framework 1.26 `Agent`s served over
  A2A 1.x with `agent_framework.a2a.A2AExecutor`. On Azure, each is a container app with internal ingress.
- **Web search:** the Foundry `web_search` tool on the Responses API, called from inside the
  researcher's `web_search` tool, on a small hosted model (`gpt-4.1-mini`). It is the only hosted
  model; Phi decides what to search for and writes everything else.
- **Workflow:** a MAF `WorkflowBuilder` graph of three executors with typed messages and two
  conditional edges, in the web app process. The web app is the original ADK frontend and the only
  public endpoint.
- **Identity:** one user-assigned managed identity pulls the images and calls the Foundry project.
  Locally, the researcher uses your `az login` token.

Findings are in [NOTES.md](NOTES.md).
