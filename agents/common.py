"""Shared pieces: the hosted Phi model client and the A2A server wrapper.

Every agent calls Phi-4-mini-instruct on Azure AI Foundry, a pay-per-token (GlobalStandard)
deployment, through its OpenAI-compatible endpoint with an Entra token: the managed identity
on Azure, your `az login` locally.
"""

import os
from typing import Literal

from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill
from agent_framework import Agent, AgentContext, AgentMiddleware, Message
from agent_framework.a2a import A2AExecutor
from agent_framework.openai import OpenAIChatCompletionClient
from pydantic import BaseModel, Field

MODEL_ENDPOINT = os.environ.get("MODEL_ENDPOINT", "")  # https://<account>.services.ai.azure.com/openai/v1
MODEL_ID = os.environ.get("MODEL_ID", "Phi-4-mini-instruct")  # the deployment name


class JudgeFeedback(BaseModel):
    """Structured feedback from the Judge agent."""

    status: Literal["pass", "fail"] = Field(
        description="Whether the research is sufficient ('pass') or needs more work ('fail')."
    )
    feedback: str = Field(
        description="Detailed feedback on what is missing or needs clarification if status is 'fail'. If 'pass', a brief confirmation."
    )


def token_provider(scope: str):
    from azure.identity import DefaultAzureCredential, get_bearer_token_provider

    return get_bearer_token_provider(DefaultAzureCredential(), scope)


def model() -> OpenAIChatCompletionClient:
    from azure.identity.aio import DefaultAzureCredential, get_bearer_token_provider
    from openai import AsyncOpenAI

    # The async client awaits its key, so the token provider is the async one. A bounded timeout
    # turns a stuck call into an error the workflow reports instead of a hung request.
    client = AsyncOpenAI(
        base_url=MODEL_ENDPOINT,
        api_key=get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"),
        timeout=float(os.environ.get("MODEL_TIMEOUT", "120")),
        max_retries=3,
    )
    return OpenAIChatCompletionClient(model=MODEL_ID, async_client=client)


class InlineInstructions(AgentMiddleware):
    """Put the agent's instructions at the top of the request's last user message.

    The hosted Phi-4-mini deployment ignores the system message, and of several user messages
    it follows the last, so the instructions have to be in the same message as the request.
    """

    def __init__(self, instructions: str):
        self.instructions = instructions.strip()

    async def process(self, context: AgentContext, call_next) -> None:
        for i in range(len(context.messages) - 1, -1, -1):
            m = context.messages[i]
            if m.role == "user" and m.text:
                context.messages[i] = Message("user", [f"{self.instructions}\n\n{m.text}"])
                break
        await call_next()


def agent(name: str, description: str, instructions: str, middleware=(), **kwargs) -> Agent:
    """A MAF Agent on the hosted Phi model, its instructions carried in the request (see above)."""
    return Agent(
        model(),
        name=name,
        description=description,
        middleware=[*middleware, InlineInstructions(instructions)],
        **kwargs,
    )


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
    (MAX_TOKENS overrides it).
    """
    import logging

    import uvicorn
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    logging.basicConfig(level=logging.INFO)
    logging.getLogger("azure.core.pipeline.policies.http_logging_policy").setLevel(logging.WARNING)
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
