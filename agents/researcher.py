"""Researcher: ADK's google_search becomes the Foundry web_search tool.

Phi-4-mini runs the agent and decides what to look up. The search itself is one Responses
API call on the Foundry project with the web_search tool, on a small hosted model
(SEARCH_DEPLOYMENT), inside an ordinary MAF tool that returns the text and its source URLs.
"""

import logging
import os
import time

from agent_framework import Agent, tool
from openai import OpenAI

from common import model, serve

ENDPOINT = os.environ.get("FOUNDRY_PROJECT_ENDPOINT", "")
SEARCH_DEPLOYMENT = os.environ.get("SEARCH_DEPLOYMENT", "gpt-4.1-mini")
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("researcher")


def _token() -> str:
    """An Entra token for https://ai.azure.com: FOUNDRY_TOKEN locally, the managed identity on Azure."""
    if os.environ.get("FOUNDRY_TOKEN"):
        return os.environ["FOUNDRY_TOKEN"]
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential().get_token("https://ai.azure.com/.default").token


@tool
def web_search(query: str) -> str:
    """Search the web and return a grounded answer with its source URLs.

    Args:
        query: What to look up.
    """
    t0 = time.time()
    client = OpenAI(base_url=f"{ENDPOINT}/openai/v1", api_key=_token())
    resp = client.responses.create(
        model=SEARCH_DEPLOYMENT,
        input=query,
        tools=[{"type": "web_search"}],
        tool_choice="required",
        include=["web_search_call.action.sources"],
    )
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
    reason = getattr(resp.incomplete_details, "reason", None)
    log.info(
        "web_search query=%r status=%s reason=%s sources=%d secs=%.1f",
        query,
        resp.status,
        reason,
        len(urls),
        time.time() - t0,
    )
    if reason == "content_filter":
        # Azure's default content filter blocks some result pages; a reworded query usually gets through.
        return f"The search for {query!r} was blocked by the content filter. Search again with a more specific query."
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
    # Phi-4-mini on Foundry Local writes a tool call as plain text unless the call is required;
    # MAF requires it for the first model turn only, so the agent still answers in text after the search.
    default_options={"tool_choice": "required"},
)

if __name__ == "__main__":
    serve(researcher, 8001)
