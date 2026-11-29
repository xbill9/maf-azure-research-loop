"""Shared pieces: the Phi model client and the A2A server wrapper.

Every agent talks to one Foundry Local server (model/serve.py) over its OpenAI-compatible API,
so the model loads once, not once per agent.
"""

import os

from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill
from agent_framework import Agent
from agent_framework.a2a import A2AExecutor
from agent_framework.openai import OpenAIChatCompletionClient

MODEL_URL = os.environ.get("MODEL_URL", "http://localhost:5273/v1")
MODEL_ID = os.environ.get("MODEL_ID", "Phi-4-mini-instruct-generic-cpu:5")


def model() -> OpenAIChatCompletionClient:
    # Foundry Local takes no API key; the client insists on one being set.
    return OpenAIChatCompletionClient(model=MODEL_ID, base_url=MODEL_URL, api_key="foundry-local")


def card(agent: Agent, url: str) -> AgentCard:
    return AgentCard(
        name=agent.name,
        description=agent.description,
        version="1.0.0",
        default_input_modes=["text"],
        default_output_modes=["text"],
        capabilities=AgentCapabilities(streaming=False),
        supported_interfaces=[AgentInterface(url=url, protocol_binding="JSONRPC", protocol_version="1.0")],
        skills=[AgentSkill(id=agent.name, name=agent.name, description=agent.description, tags=[agent.name])],
    )


def serve(agent: Agent, port: int, max_tokens: int) -> None:
    """Serve the agent over A2A 1.x at `/`, with its card at /.well-known/agent-card.json and a /ping probe.

    PORT overrides the port (Container Apps sets the target port); PUBLIC_URL is the address the
    card advertises, which the caller then sends its requests to. max_tokens caps each model reply
    (MAX_TOKENS overrides it): on CPU a reply takes time in proportion to its length.
    """
    import uvicorn
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    port = int(os.environ.get("PORT", port))
    public = card(agent, os.environ.get("PUBLIC_URL", f"http://localhost:{port}/"))
    handler = DefaultRequestHandler(
        agent_executor=A2AExecutor(
            agent, run_kwargs={"options": {"max_tokens": int(os.environ.get("MAX_TOKENS", max_tokens))}}
        ),
        task_store=InMemoryTaskStore(),
        agent_card=public,
    )
    app = Starlette(
        routes=[
            Route("/ping", lambda _: JSONResponse({"status": "Healthy"})),
            *create_agent_card_routes(public),
            *create_jsonrpc_routes(handler, "/"),
        ]
    )
    uvicorn.run(app, host="0.0.0.0", port=port)
