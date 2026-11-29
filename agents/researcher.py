"""Researcher: ADK's google_search becomes the Foundry web_search tool.

Phi-4-mini runs the agent and decides what to look up. The search itself is one Responses
API call on the Foundry project with the web_search tool, on a small hosted model
(SEARCH_DEPLOYMENT), inside an ordinary MAF tool that returns the text and its source URLs.
"""

import contextvars
import logging
import os
import time

from agent_framework import Agent, AgentContext, AgentMiddleware, tool
from openai import OpenAI

from common import model, serve

ENDPOINT = os.environ.get("FOUNDRY_PROJECT_ENDPOINT", "")
SEARCH_DEPLOYMENT = os.environ.get("SEARCH_DEPLOYMENT", "gpt-4.1-mini")
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("researcher")
# The topic of the request being served: the first line of its latest user message.
TOPIC: contextvars.ContextVar[str] = contextvars.ContextVar("topic", default="")


class RememberTopic(AgentMiddleware):
    """Keep the request's topic where web_search can fall back on it."""

    async def process(self, context: AgentContext, call_next) -> None:
        users = [m for m in context.messages if m.role == "user" and m.text]
        token = TOPIC.set(users[-1].text.strip().splitlines()[0] if users else "")
        try:
            await call_next()
        finally:
            TOPIC.reset(token)


def _token() -> str:
    """An Entra token for https://ai.azure.com: FOUNDRY_TOKEN locally, the managed identity on Azure."""
    if os.environ.get("FOUNDRY_TOKEN"):
        return os.environ["FOUNDRY_TOKEN"]
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential().get_token("https://ai.azure.com/.default").token


def _search(query: str):
    client = OpenAI(base_url=f"{ENDPOINT}/openai/v1", api_key=_token())
    return client.responses.create(
        model=SEARCH_DEPLOYMENT,
        input=query,
        tools=[{"type": "web_search"}],
        tool_choice="required",
        include=["web_search_call.action.sources"],
    )


def _blocked(resp) -> bool:
    return getattr(resp.incomplete_details, "reason", None) == "content_filter"


@tool
def web_search(query: str = "") -> str:
    """Search the web and return a grounded answer with its source URLs.

    Args:
        query: What to look up.
    """
    # Optional on purpose: with `query` required, Foundry Local checks Phi's forced call against
    # the schema and fails the whole request with a 500 when Phi leaves the argument out.
    query = query.strip() or TOPIC.get()
    t0 = time.time()
    resp, tries = _search(query), 1
    if _blocked(resp):
        # Azure's default content filter blocks some result sets for a bare topic ("Curling");
        # the same topic phrased as a research request gets through.
        resp, tries = _search(f"Find comprehensive, factual information about: {query}"), 2
    urls = []
    for item in resp.output:
        if item.type == "web_search_call":
            for s in getattr(item.action, "sources", None) or []:
                if s.url not in urls:
                    urls.append(s.url)
        for c in getattr(item, "content", None) or []:
            for a in getattr(c, "annotations", None) or []:
                if a.type == "url_citation" and a.url not in urls:
                    urls.append(a.url)
    log.info(
        "web_search query=%r tries=%d status=%s blocked=%s sources=%d secs=%.1f",
        query,
        tries,
        resp.status,
        _blocked(resp),
        len(urls),
        time.time() - t0,
    )
    if _blocked(resp):
        return f"The search for {query!r} was blocked by the content filter. No results."
    return resp.output_text + "\n\nSources:\n" + "\n".join(f"- {u}" for u in urls)


researcher = Agent(
    model(),
    name="researcher",
    description="Gathers information on a topic using web search.",
    instructions="""
    You are an expert researcher. Your goal is to find comprehensive and accurate information on the user's topic.
    Summarize your findings clearly.
    If you receive feedback that your research is insufficient, use the feedback to refine your next search.
    DO NOT output any function calls. Provide your research directly as text.
    """,
    tools=[web_search],
    middleware=[RememberTopic()],
    # Phi-4-mini on Foundry Local writes a tool call as plain text unless the call is required;
    # MAF requires it for the first model turn only, so the agent still answers in text after the search.
    default_options={"tool_choice": "required"},
)

if __name__ == "__main__":
    serve(researcher, 8001, max_tokens=1024)
