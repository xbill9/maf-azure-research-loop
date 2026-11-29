"""Researcher: ADK's google_search becomes the Foundry web_search tool.

Hosted Phi-4-mini-instruct does not call tools, so the search runs before the model turn: a MAF
agent middleware searches for the request (the topic, plus the judge's feedback on a retry) and
adds the results to the conversation, and Phi writes the research from them. The search is one
Responses API call on the Foundry project with the web_search tool, on a small hosted model
(SEARCH_DEPLOYMENT), and returns the text with its source URLs.
"""

import asyncio
import logging
import os
import time

from agent_framework import AgentContext, AgentMiddleware, Message
from openai import OpenAI

from common import agent, serve, token_provider

ENDPOINT = os.environ.get("FOUNDRY_PROJECT_ENDPOINT", "")
SEARCH_DEPLOYMENT = os.environ.get("SEARCH_DEPLOYMENT", "gpt-4.1-mini")
FEEDBACK_MARK = "Feedback:"  # the orchestrator's retry prompt puts the judge's feedback after this
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("researcher")
_token = token_provider("https://ai.azure.com/.default")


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


def web_search(query: str) -> str:
    """Search the web and return a grounded answer with its source URLs."""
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
        query[:200],
        tries,
        resp.status,
        _blocked(resp),
        len(urls),
        time.time() - t0,
    )
    if _blocked(resp):
        return f"The search for {query!r} was blocked by the content filter. No results."
    return resp.output_text + "\n\nSources:\n" + "\n".join(f"- {u}" for u in urls)


def query_for(request: str) -> str:
    """The topic (first line of the request), with the judge's feedback when this is a retry."""
    topic = request.strip().splitlines()[0]
    if FEEDBACK_MARK in request:
        return f"{topic}. {request.split(FEEDBACK_MARK, 1)[1].strip()[:400]}"
    return topic


class SearchFirst(AgentMiddleware):
    """Run web_search for the request and hand Phi the results before it answers."""

    async def process(self, context: AgentContext, call_next) -> None:
        for i in range(len(context.messages) - 1, -1, -1):
            m = context.messages[i]
            if m.role == "user" and m.text:
                results = await asyncio.to_thread(web_search, query_for(m.text))
                # Same message as the request: the hosted Phi follows only the last user message.
                context.messages[i] = Message(
                    "user", [f"{m.text}\n\nWeb search results for this request:\n\n{results}"]
                )
                break
        await call_next()


researcher = agent(
    name="researcher",
    description="Gathers information on a topic using web search.",
    instructions="""
    You are an expert researcher. Your goal is to find comprehensive and accurate information on the user's topic.
    Summarize your findings clearly.
    If you receive feedback that your research is insufficient, use the feedback to refine your next search.
    DO NOT output any function calls. Provide your research directly as text.
    """,
    middleware=[SearchFirst()],
)

if __name__ == "__main__":
    serve(researcher, 8001, max_tokens=1024)
